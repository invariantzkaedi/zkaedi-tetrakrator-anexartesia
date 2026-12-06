#!/usr/bin/env python3
"""Loopback-only HTTP server & sequential RTX 5070 / NPU compute bridge for docs/showcase/."""

from __future__ import annotations

import argparse
import json
import mimetypes
import subprocess
import sys
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
SHOWCASE_DIR = (REPO_ROOT / "docs" / "showcase").resolve()
REPORTS_DIR = REPO_ROOT / "reports"
CLI_PATH = REPO_ROOT / "tools" / "zkaedi_cli.py"

ALLOWED_JOBS = (
    "grover-2d",
    "grover-3d",
    "fhn-prime",
    "yoshida-md",
    "schrodinger",
    "npu-surrogate",
    "catalyst-evo",
    "wasm-parity",
    "courtroom-zcc",
    "fuzz-async",
    "ship-gate",
    "showcase",
    "stop-gate",
)

_GPU_LOCK = threading.Lock()
_STATE_LOCK = threading.Lock()
_STATE: Dict[str, Any] = {
    "busy": False,
    "active_job": None,
    "last_run": None,
}

_OMIT_KEYS = {
    "wasm_base64",
    "heatmap_64x64",
    "equatorial_slice_32x32",
    "u_snapshot_64x64",
    "prob_snapshot_64x64",
    "potential_slice_64x64",
}


def _compact_receipt(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {
            k: ("<omitted>" if k in _OMIT_KEYS else _compact_receipt(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return obj[:16] if len(obj) > 32 else [_compact_receipt(v) for v in obj]
    return obj


def _collect_receipt_summaries() -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    if not REPORTS_DIR.exists():
        return out
    for p in sorted(REPORTS_DIR.glob("*_RECEIPT.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            out[p.name] = {"error": str(exc)}
            continue
        out[p.name] = _compact_receipt(data)
    return out


class ShowcaseHandler(BaseHTTPRequestHandler):
    """Serve docs/showcase/ statically and dispatch serialized zkaedi_cli.py jobs."""

    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_security_headers(self) -> None:
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' data: blob:; connect-src 'self';",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")

    def _send_bytes(self, status: int, content_type: str, payload: bytes) -> None:
        self.send_response(status)
        self._send_security_headers()
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, status: int, data: Dict[str, Any]) -> None:
        raw = json.dumps(data, indent=2).encode("utf-8")
        self._send_bytes(status, "application/json; charset=utf-8", raw)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        req_path = parsed.path

        if req_path == "/api/status":
            with _STATE_LOCK:
                snap = dict(_STATE)
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "busy": snap["busy"],
                    "active_job": snap["active_job"],
                    "allowed_jobs": list(ALLOWED_JOBS),
                    "last_run": snap["last_run"],
                },
            )
            return

        if req_path == "/api/receipts":
            self._send_json(HTTPStatus.OK, {"ok": True, "receipts": _collect_receipt_summaries()})
            return

        rel = "index.html" if req_path in ("/", "") else req_path.lstrip("/")
        candidate = (SHOWCASE_DIR / rel).resolve()
        if not candidate.is_relative_to(SHOWCASE_DIR) or not candidate.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": f"Not found: {req_path}"})
            return

        mime, _ = mimetypes.guess_type(str(candidate))
        content_type = mime or "application/octet-stream"
        if content_type.startswith("text/") or content_type == "application/javascript":
            content_type = f"{content_type}; charset=utf-8"
        self._send_bytes(HTTPStatus.OK, content_type, candidate.read_bytes())

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/run":
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": f"Unknown endpoint: {parsed.path}"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Invalid Content-Length"})
            return

        if length <= 0 or length > 65536:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Request body missing or too large"})
            return

        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"Malformed JSON: {exc}"})
            return

        job = body.get("job") if isinstance(body, dict) else None
        if not isinstance(job, str) or job not in ALLOWED_JOBS:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "error": f"Invalid job {job!r}; allowed: {list(ALLOWED_JOBS)}"},
            )
            return

        if not _GPU_LOCK.acquire(blocking=False):
            with _STATE_LOCK:
                cur = _STATE.get("active_job")
            self._send_json(
                HTTPStatus.CONFLICT,
                {"ok": False, "error": f"Compute bridge busy running {cur!r}"},
            )
            return

        try:
            with _STATE_LOCK:
                _STATE["busy"] = True
                _STATE["active_job"] = job
            t0 = time.perf_counter()
            proc = subprocess.run(
                [sys.executable, str(CLI_PATH), job],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=300,
            )
            rc = proc.returncode
            out_txt = proc.stdout or ""
            if rc == 0 and job not in ("showcase", "stop-gate"):
                sc = subprocess.run(
                    [sys.executable, str(CLI_PATH), "showcase"],
                    cwd=str(REPO_ROOT),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    timeout=60,
                )
                if sc.returncode != 0:
                    rc = sc.returncode
                    out_txt = out_txt + "\n" + (sc.stdout or "")
            elapsed = max(time.perf_counter() - t0, 1e-6)
            tail = "\n".join(out_txt.strip().splitlines()[-20:])
            summary = {
                "ok": rc == 0,
                "job": job,
                "returncode": rc,
                "elapsed_seconds": round(elapsed, 3),
                "tail": tail,
            }
            with _STATE_LOCK:
                _STATE["last_run"] = summary
            self._send_json(HTTPStatus.OK if rc == 0 else HTTPStatus.INTERNAL_SERVER_ERROR, summary)
        except subprocess.TimeoutExpired as exc:
            elapsed = max(time.perf_counter() - t0, 1e-6)
            raw_out = exc.stdout
            if isinstance(raw_out, bytes):
                out_txt = raw_out.decode("utf-8", errors="replace")
            else:
                out_txt = raw_out or ""
            tail = "\n".join(out_txt.strip().splitlines()[-20:])
            summary = {
                "ok": False,
                "job": job,
                "returncode": -1,
                "elapsed_seconds": round(elapsed, 3),
                "error": f"Job {job!r} timed out after {exc.timeout}s",
                "tail": tail,
            }
            with _STATE_LOCK:
                _STATE["last_run"] = summary
            self._send_json(HTTPStatus.GATEWAY_TIMEOUT, summary)
        finally:
            with _STATE_LOCK:
                _STATE["busy"] = False
                _STATE["active_job"] = None
            _GPU_LOCK.release()


def create_server(port: int = 8787) -> ThreadingHTTPServer:
    """Bind strictly to 127.0.0.1 for local-only compute bridge access."""
    return ThreadingHTTPServer(("127.0.0.1", port), ShowcaseHandler)


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve ZKAEDI Core Showcase & Live RTX 5070 Compute Bridge")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--open", action="store_true", help="Open loopback showcase URL in default browser")
    args = parser.parse_args()

    if not (1024 <= args.port <= 65535 or args.port == 0):
        raise ValueError(f"Port must be 0 or 1024..65535, got {args.port}")

    srv = create_server(port=args.port)
    bound_port = srv.server_address[1]
    url = f"http://127.0.0.1:{bound_port}/"
    print(f"[+] ZKAEDI Showcase & Live RTX 5070 Bridge listening on {url}")
    if args.open:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n[+] Shutting down Showcase Bridge.")
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
