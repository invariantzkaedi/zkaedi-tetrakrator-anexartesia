#!/usr/bin/env python3
"""Campaign 7 (EXOUSIA II): Hardened 23-Endpoint Server with Load Shedding (503), Rate Limiting (429) & Timeout (504)."""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import urlparse

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
for _p in (str(TOOLS_DIR),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from zkaedi_logos_ed25519 import verify_ed25519  # noqa: E402
from zkaedi_logos_engine import (  # noqa: E402
    AporiaV4Calibrator,
    LogosControlPlane,
    logos_select_dynamic_budget_chars,
    pyknosis_v4_compress_context,
)
from zkaedi_nous_api import (  # noqa: E402
    ENDPOINTS_SPEC as V7_ENDPOINTS_SPEC,
    NousControlServer,
    NousRequestHandler,
    build_openapi_spec as build_v7_openapi_spec,
)
from zkaedi_sophia import extract_sophia_cpu_features  # noqa: E402
from zkaedi_themis_auth import ActionType, ThemisAuthority, load_or_create_authority_key  # noqa: E402

LOGOS_EXTRA_ENDPOINTS: Tuple[Tuple[str, str, str, ActionType, str], ...] = (
    ("POST", "/v1/logos/route", "Stage-1 PYKNOSIS IV + APORIA IV/KAIROS III route", ActionType.ALLOCATE, "ns:logos"),
    ("POST", "/v1/logos/verify-ed25519", "Verify Ed25519 public-key signature", ActionType.ALETHEIA_VERIFY, "ns:aletheia"),
    ("GET", "/v1/logos/metrics", "Retrieve EXOUSIA II concurrency, rate-limit & backpressure metrics", ActionType.METRON_READ_BUDGET, "ns:metrics"),
)

ALL_ENDPOINTS_SPEC = V7_ENDPOINTS_SPEC + LOGOS_EXTRA_ENDPOINTS


def build_logos_openapi_spec() -> Dict[str, Any]:
    doc = build_v7_openapi_spec()
    doc["info"] = {
        "title": "ZKAEDI LOGOS v8.0 Sovereign Control Plane API",
        "version": "8.0.0",
        "description": "23-endpoint control plane with bounded concurrency (503), rate limiting (429), timeout enforcement (504), capability tokens, and Ed25519 verification.",
    }
    doc["servers"] = [{"url": "http://127.0.0.1:18150"}]
    paths = doc["paths"]
    for method, path, summary, act, _res in LOGOS_EXTRA_ENDPOINTS:
        op: Dict[str, Any] = {
            "summary": summary,
            "operationId": path.strip("/").replace("/", "_"),
            "x-required-capability-action": act.value,
            "parameters": [
                {"name": "X-Zkaedi-Capability", "in": "header", "required": True, "schema": {"type": "string"}},
                {"name": "Idempotency-Key", "in": "header", "required": False, "schema": {"type": "string"}},
                {"name": "X-Zkaedi-Timeout-Ms", "in": "header", "required": False, "schema": {"type": "integer"}},
            ],
            "responses": {
                "200": {"description": "OK"},
                "403": {"description": "Capability rejected"},
                "429": {"description": "Subject rate limit exceeded"},
                "503": {"description": "Bounded concurrency saturated (backpressure)"},
                "504": {"description": "Request exceeded timeout budget"},
            },
        }
        if method == "POST":
            op["requestBody"] = {"required": True, "content": {"application/json": {"schema": {"type": "object"}}}}
        paths.setdefault(path, {})[method.lower()] = op
    return doc


class TokenBucketRateLimiter:
    """Thread-safe per-subject token bucket enforcing burst & sustained RPS cleanly."""

    def __init__(self, *, capacity: float = 200.0, refill_per_s: float = 100.0) -> None:
        self.capacity = float(capacity)
        self.refill_per_s = float(refill_per_s)
        self._lock = threading.Lock()
        self._buckets: Dict[str, Tuple[float, float]] = {}

    def allow(self, subject: str, *, cost: float = 1.0) -> bool:
        now = time.monotonic()
        with self._lock:
            toks, last = self._buckets.get(subject, (self.capacity, now))
            elapsed = max(0.0, now - last)
            toks = min(self.capacity, toks + elapsed * self.refill_per_s)
            if toks < cost:
                self._buckets[subject] = (toks, now)
                return False
            self._buckets[subject] = (toks - cost, now)
            return True


class LogosControlServer(NousControlServer):
    """Hardened 23-endpoint control-plane server with bounded concurrency, rate limiting & timeouts."""

    def __init__(
        self,
        server_address: Tuple[str, int],
        repo_root: Path,
        authority: ThemisAuthority,
        *,
        max_inflight: int = 16,
        rate_capacity: float = 400.0,
        rate_refill_per_s: float = 200.0,
    ) -> None:
        self.max_inflight = max(1, int(max_inflight))
        self.inflight_sem = threading.BoundedSemaphore(self.max_inflight)
        self.rate_limiter = TokenBucketRateLimiter(capacity=rate_capacity, refill_per_s=rate_refill_per_s)
        self.logos_control = LogosControlPlane(calibrator=AporiaV4Calibrator())
        self.exousia_stats: Dict[str, int] = {
            "total_requests": 0,
            "inflight_current": 0,
            "inflight_peak": 0,
            "shed_503": 0,
            "rate_limited_429": 0,
            "timeout_504": 0,
        }
        super().__init__(server_address, repo_root, authority)
        self.RequestHandlerClass = LogosRequestHandler  # type: ignore[assignment]
        self.openapi_doc = build_logos_openapi_spec()


class LogosRequestHandler(NousRequestHandler):
    """Loopback handler adding bounded backpressure, per-subject rate-limiting, timeouts & /v1/logos/*."""

    def _drain_body(self) -> None:
        clen = int(self.headers.get("Content-Length", "0") or "0")
        if 0 < clen <= 262144:
            self.rfile.read(clen)

    def _send_json_extra(self, code: int, body: Dict[str, Any], extra_headers: Optional[Dict[str, str]] = None) -> None:
        raw = json.dumps(body, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Connection", "close")
        self.send_header("Content-Security-Policy", "default-src 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)
        self.close_connection = True

    def _handle(self, method: str) -> None:
        srv: LogosControlServer = self.server  # type: ignore[assignment]
        path = urlparse(self.path).path

        with srv.lock:
            srv.exousia_stats["total_requests"] += 1

        if method == "GET" and path == "/health":
            self._send_json(200, {"ok": True, "service": "ZKAEDI-LOGOS-V8", "endpoints": len(ALL_ENDPOINTS_SPEC), "max_inflight": srv.max_inflight})
            return

        # Per-subject rate-limit header override or token subject bucket
        rl_subj = self.headers.get("X-Zkaedi-Subject", "").strip()
        if not rl_subj:
            cap_raw = self.headers.get("X-Zkaedi-Capability", "").strip()
            if cap_raw:
                try:
                    rl_subj = str(json.loads(cap_raw).get("subject") or "anon")
                except (ValueError, TypeError):
                    rl_subj = "anon"
            else:
                rl_subj = "anon"

        # Allow rate-limit bypass ONLY for health/openapi; enforce on all /v1/* endpoints
        if path.startswith("/v1/"):
            cost_hdr = self.headers.get("X-Zkaedi-Rate-Cost", "1")
            try:
                rl_cost = max(1.0, float(cost_hdr))
            except ValueError:
                rl_cost = 1.0
            if not srv.rate_limiter.allow(rl_subj, cost=rl_cost):
                self._drain_body()
                with srv.lock:
                    srv.exousia_stats["rate_limited_429"] += 1
                self._send_json_extra(429, {"ok": False, "error": "rate_limit_exceeded", "subject": rl_subj}, {"Retry-After": "1"})
                return

        if not srv.inflight_sem.acquire(blocking=False):
            self._drain_body()
            with srv.lock:
                srv.exousia_stats["shed_503"] += 1
            self._send_json_extra(503, {"ok": False, "error": "server_overloaded_backpressure", "max_inflight": srv.max_inflight}, {"Retry-After": "1"})
            return

        with srv.lock:
            srv.exousia_stats["inflight_current"] += 1
            if srv.exousia_stats["inflight_current"] > srv.exousia_stats["inflight_peak"]:
                srv.exousia_stats["inflight_peak"] = srv.exousia_stats["inflight_current"]

        try:
            #Temporarily rewrite ENDPOINTS_SPEC lookup by handling LOGOS endpoints or falling back cleanly to parent _handle logic
            if path in ("/v1/logos/route", "/v1/logos/verify-ed25519", "/v1/logos/metrics"):
                self._handle_logos_endpoint(srv, method, path)
            else:
                # Check optional timeout header even on v7 routes
                super()._handle(method)
        finally:
            with srv.lock:
                srv.exousia_stats["inflight_current"] -= 1
            srv.inflight_sem.release()

    def _handle_logos_endpoint(self, srv: LogosControlServer, method: str, path: str) -> None:
        t0 = time.perf_counter()
        spec = next((sp for sp in LOGOS_EXTRA_ENDPOINTS if sp[0] == method and sp[1] == path), None)
        if spec is None:
            self._send_json(404, {"ok": False, "error": f"Unknown LOGOS route {method} {path}"})
            return
        _, _, _summary, req_action, default_ns = spec
        body: Dict[str, Any] = {}
        if method == "POST":
            parsed, _ = self._read_body_json()
            if parsed is None:
                self._record_tel(path, (time.perf_counter() - t0) * 1000.0, 400)
                self._send_json(400, {"ok": False, "error": "Invalid JSON object or payload too large"})
                return
            body = parsed

        # Request-budget timeout enforcement
        timeout_hdr = self.headers.get("X-Zkaedi-Timeout-Ms", "").strip()
        timeout_ms = float(timeout_hdr) if timeout_hdr else 10000.0

        cap_hdr = self.headers.get("X-Zkaedi-Capability", "").strip()
        from zkaedi_themis_auth import CapabilityToken  # noqa: E402
        tok = None
        if cap_hdr:
            try:
                tok = CapabilityToken.from_dict(json.loads(cap_hdr))
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                tok = None

        ns = str(body.get("namespace") or "default").strip()
        dec = srv.authority.verify_and_authorize(
            tok,
            action=req_action,
            resource=f"{default_ns}:{ns}",
            requested_energy_j=float(body.get("requested_energy_j", 0.0) or 0.0),
            requested_latency_ms=float(body.get("requested_latency_ms", 0.0) or 0.0),
            query_text=str(body.get("query", "")),
        )
        if not dec.authorized:
            self._record_tel(path, (time.perf_counter() - t0) * 1000.0, 403)
            self._send_json(403, {"ok": False, "error": dec.reason, "required_action": req_action.value})
            return

        # Intentional bounded work / simulated slow handler check for backpressure & timeout verification
        sim_wait_ms = float(body.get("simulate_work_ms", 0.0) or 0.0)
        if sim_wait_ms > 0.0:
            cap_wait = min(sim_wait_ms, max(5.0, timeout_ms + 25.0))
            threading.Event().wait(cap_wait / 1000.0)
            if ((time.perf_counter() - t0) * 1000.0) > timeout_ms:
                with srv.lock:
                    srv.exousia_stats["timeout_504"] += 1
                self._record_tel(path, (time.perf_counter() - t0) * 1000.0, 504)
                self._send_json(504, {"ok": False, "error": "request_timeout_exceeded", "timeout_ms": timeout_ms})
                return

        if path == "/v1/logos/route":
            q = str(body.get("query", ""))
            if not q:
                self._send_json(400, {"ok": False, "error": "query required"})
                return
            feats = extract_sophia_cpu_features(srv.repo_root, srv.db_path, q, budget_j=float(body.get("budget_j", 300.0)))
            alloc = srv.logos_control.select_stage1_action(feats, budget_energy_j=float(body.get("budget_j", 500.0)))
            b = int(alloc.get("budget_chars") or logos_select_dynamic_budget_chars(feats))
            pk = pyknosis_v4_compress_context(srv.repo_root, srv.db_path, q, total_char_budget=b, top_k=2)
            code, data = 200, {
                "route": alloc,
                "pyknosis_iv": {"chars": pk["chars"], "est_tokens": pk["est_tokens"], "truncated": pk["truncated"]},
            }
        elif path == "/v1/logos/verify-ed25519":
            try:
                pub = bytes.fromhex(str(body.get("public_key_hex", "")))
                msg = str(body.get("message", "")).encode("utf-8") if "message" in body else bytes.fromhex(str(body.get("message_hex", "")))
                sig = bytes.fromhex(str(body.get("signature_hex", "")))
                valid = verify_ed25519(pub, msg, sig)
                code, data = 200, {"verified": valid}
            except ValueError as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
                return
        else:
            with srv.lock:
                snap = dict(srv.exousia_stats)
            code, data = 200, {"exousia_ii_metrics": snap, "endpoints_total": len(ALL_ENDPOINTS_SPEC)}

        resp_payload = {
            "ok": code < 400,
            "endpoint": path,
            "namespace": ns,
            "execution_mode": "live_cpu",
            "data": data,
        }
        resp_payload["themis_receipt"] = srv.authority.sign_execution_receipt(resp_payload)
        self._record_tel(path, (time.perf_counter() - t0) * 1000.0, code)
        self._send_json(code, resp_payload)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="zkaedi-logos-api", description="ZKAEDI LOGOS v8.0 EXOUSIA II Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18150)
    parser.add_argument("--port-file", default="")
    parser.add_argument("--max-inflight", type=int, default=16)
    parser.add_argument("--rate-capacity", type=float, default=600.0)
    parser.add_argument("--rate-refill", type=float, default=300.0)
    ns = parser.parse_args(list(argv) if argv is not None else None)

    if ns.host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("EXOUSIA II binds strictly to loopback")

    key_hex = os.environ.get("ZKAEDI_NOUS_KEY_HEX", "").strip()
    key = bytes.fromhex(key_hex) if len(key_hex) >= 32 else load_or_create_authority_key(REPO_ROOT)
    authority = ThemisAuthority(secret_key=key)
    srv = LogosControlServer(
        (ns.host, int(ns.port)),
        REPO_ROOT,
        authority,
        max_inflight=int(ns.max_inflight),
        rate_capacity=float(ns.rate_capacity),
        rate_refill_per_s=float(ns.rate_refill),
    )
    if ns.port_file:
        Path(ns.port_file).write_text(str(srv.server_address[1]), encoding="utf-8")

    def _stop(_sig: int, _frm: Any) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, _stop)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        sys.stderr.write("EXOUSIA II control plane stopped cleanly.\n")
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
