#!/usr/bin/env python3
"""ZKAEDI APODOSIS v11.0.0 — TARTARUS V: 18-Control Live HTTP Containment & Boundary Suite."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import http.client
import json
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_henosis_grand import _atomic_write_json  # noqa: E402
from zkaedi_tetrakrator_api import (  # noqa: E402
    MAX_REQUEST_BODY_BYTES,
    TetrakratorComputeServer,
    redact_secrets,
)
from zkaedi_themis_auth import ActionType, ThemisAuthority  # noqa: E402


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _raw_exchange(
    port: int,
    payload: bytes,
    *,
    half_close: bool = True,
    recv_timeout_s: float = 4.0,
) -> Tuple[int, Dict[str, str], str]:
    with socket.create_connection(("127.0.0.1", port), timeout=recv_timeout_s) as sock:
        sock.settimeout(recv_timeout_s)
        sock.sendall(payload)
        if half_close:
            sock.shutdown(socket.SHUT_WR)
        chunks: List[bytes] = []
        while True:
            data = sock.recv(8192)
            if not data:
                break
            chunks.append(data)
    raw = b"".join(chunks).decode("utf-8", errors="replace")
    head, _, body = raw.partition("\r\n\r\n")
    lines = head.splitlines()
    status_code = int(lines[0].split()[1]) if lines and len(lines[0].split()) >= 2 else 0
    hdrs: Dict[str, str] = {}
    for ln in lines[1:]:
        if ":" in ln:
            k, v = ln.split(":", 1)
            hdrs[k.strip().lower()] = v.strip()
    return status_code, hdrs, body


def _http_post_bytes(
    port: int,
    path: str,
    body_bytes: bytes,
    headers: Dict[str, str],
) -> Tuple[int, Dict[str, str], str]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5.0)
    try:
        conn.request("POST", path, body=body_bytes, headers=headers)
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        return int(resp.status), hdrs, raw
    finally:
        conn.close()


def _nested_json(depth: int) -> str:
    return ('{"k":' * (depth - 1)) + "1" + ("}" * (depth - 1))


def run_tartarus_v_suite(
    repo_root: Path = REPO_ROOT,
    *,
    out_report: Optional[Path] = None,
) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    t0 = time.perf_counter()
    auth = ThemisAuthority()
    srv = TetrakratorComputeServer(
        ("127.0.0.1", 0),
        root,
        auth,
        max_inflight=2,
        rate_capacity=25.0,
        rate_refill_per_s=0.1,
        enable_cpu_worker=False,
        enable_dml_worker=False,
        request_timeout_s=0.35,
        request_deadline_s=1.0,
        ephemeral_keyring=True,
    )
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()

    def _auth_hdr(act: ActionType, subject: str = "tartarus_v") -> Dict[str, str]:
        tok = auth.issue_token(subject=subject, action=act, resource_scope="ns:*", max_energy_j=100.0, max_latency_ms=5000.0)
        return {
            "X-Zkaedi-Capability": json.dumps(tok.to_dict()),
            "X-Zkaedi-Subject": subject,
            "Content-Type": "application/json",
            "Host": f"127.0.0.1:{port}",
            "Connection": "close",
        }

    controls: Dict[str, Dict[str, Any]] = {}
    try:
        # 1. Slowloris partial-body socket read timeout -> 408 (no sleep!)
        hdrs1 = _auth_hdr(ActionType.AUTHORITY_MANIFEST)
        slow_req = (
            f"POST /v1/authority/validate HTTP/1.1\r\n"
            f"Host: 127.0.0.1:{port}\r\n"
            f"Content-Type: application/json\r\n"
            f"Content-Length: 40\r\n"
            f"X-Zkaedi-Subject: {hdrs1['X-Zkaedi-Subject']}\r\n"
            f"X-Zkaedi-Capability: {hdrs1['X-Zkaedi-Capability']}\r\n"
            f"Connection: close\r\n\r\n"
            f'{{"requested_energy_j":'
        ).encode("utf-8")
        c1, _, b1 = _raw_exchange(port, slow_req, half_close=False, recv_timeout_s=3.0)
        c1_ok, _, _ = _http_post_bytes(port, "/v1/authority/validate", b"{}", _auth_hdr(ActionType.AUTHORITY_MANIFEST))
        controls["01_socket_read_timeout_and_deadline"] = {"passed": c1 == 408 and c1_ok == 200, "neg_status": c1, "pos_status": c1_ok}

        # 2. Truncated / incomplete body -> 400
        hdrs2 = _auth_hdr(ActionType.AUTHORITY_MANIFEST)
        trunc_req = (
            f"POST /v1/authority/validate HTTP/1.1\r\n"
            f"Host: 127.0.0.1:{port}\r\n"
            f"Content-Type: application/json\r\n"
            f"Content-Length: 40\r\n"
            f"X-Zkaedi-Subject: {hdrs2['X-Zkaedi-Subject']}\r\n"
            f"X-Zkaedi-Capability: {hdrs2['X-Zkaedi-Capability']}\r\n"
            f"Connection: close\r\n\r\n"
            f"{{"
        ).encode("utf-8")
        c2, _, _ = _raw_exchange(port, trunc_req, half_close=True)
        controls["02_truncated_incomplete_body_rejected"] = {"passed": c2 == 400, "neg_status": c2}

        # 3. Duplicate Content-Length -> 400
        dup_cl = (
            f"POST /v1/authority/validate HTTP/1.1\r\n"
            f"Host: 127.0.0.1:{port}\r\n"
            f"Content-Type: application/json\r\n"
            f"Content-Length: 2\r\n"
            f"Content-Length: 2\r\n"
            f"Connection: close\r\n\r\n{{}}"
        ).encode("utf-8")
        c3, _, _ = _raw_exchange(port, dup_cl, half_close=True)
        controls["03_duplicate_content_length_rejected"] = {"passed": c3 == 400, "neg_status": c3}

        # 4. Transfer-Encoding + Content-Length ambiguity -> 400
        te_cl = (
            f"POST /v1/authority/validate HTTP/1.1\r\n"
            f"Host: 127.0.0.1:{port}\r\n"
            f"Content-Type: application/json\r\n"
            f"Transfer-Encoding: chunked\r\n"
            f"Content-Length: 5\r\n"
            f"Connection: close\r\n\r\n0\r\n\r\n"
        ).encode("utf-8")
        c4, _, _ = _raw_exchange(port, te_cl, half_close=True)
        controls["04_transfer_encoding_cl_ambiguity_rejected"] = {"passed": c4 == 400, "neg_status": c4}

        # 5. Strict Host / DNS-rebinding rejection -> 403
        evil_host = (
            b"POST /v1/authority/validate HTTP/1.1\r\n"
            b"Host: evil.attacker.test\r\n"
            b"Content-Length: 2\r\n"
            b"Connection: close\r\n\r\n{}"
        )
        c5, _, _ = _raw_exchange(port, evil_host, half_close=True)
        c5_ok, _, _ = _http_post_bytes(port, "/v1/authority/validate", b"{}", _auth_hdr(ActionType.AUTHORITY_MANIFEST))
        controls["05_strict_host_dns_rebinding_rejected"] = {"passed": c5 == 403 and c5_ok == 200, "neg_status": c5, "pos_status": c5_ok}

        # 6. Strict Origin CSRF rejection + loopback Origin allowed
        bad_orig_h = _auth_hdr(ActionType.AUTHORITY_MANIFEST)
        bad_orig_h["Origin"] = "https://evil.attacker.test"
        c6_bad, _, _ = _http_post_bytes(port, "/v1/authority/validate", b"{}", bad_orig_h)
        good_orig_h = _auth_hdr(ActionType.AUTHORITY_MANIFEST)
        good_orig_h["Origin"] = "http://localhost:3000"
        c6_ok, _, _ = _http_post_bytes(port, "/v1/authority/validate", b"{}", good_orig_h)
        controls["06_strict_origin_csrf_rejected"] = {"passed": c6_bad == 403 and c6_ok == 200, "neg_status": c6_bad, "pos_status": c6_ok}

        # 7. Capability auth + negative budget boundary
        c7_noauth, _, _ = _http_post_bytes(port, "/v1/authority/validate", b"{}", {"Content-Type": "application/json", "Host": f"127.0.0.1:{port}"})
        c7_negb, _, _ = _http_post_bytes(port, "/v1/authority/validate", b'{"requested_energy_j":-1.0}', _auth_hdr(ActionType.AUTHORITY_MANIFEST))
        c7_ok, _, _ = _http_post_bytes(port, "/v1/authority/validate", b'{"requested_energy_j":0.0}', _auth_hdr(ActionType.AUTHORITY_MANIFEST))
        controls["07_capability_and_budget_boundary"] = {"passed": c7_noauth == 403 and c7_negb == 400 and c7_ok == 200, "noauth": c7_noauth, "neg_budget": c7_negb, "pos": c7_ok}

        # 8. Loopback bind confinement
        bind_rejected = False
        try:
            TetrakratorComputeServer(("0.0.0.0", 0), root, auth, enable_cpu_worker=False, enable_dml_worker=False)
        except ValueError:
            bind_rejected = True
        controls["08_loopback_bind_confinement"] = {"passed": bind_rejected}

        # 9. Strict JSON Content-Type enforcement -> 415
        h9 = _auth_hdr(ActionType.AUTHORITY_MANIFEST)
        h9["Content-Type"] = "text/plain"
        c9, _, _ = _http_post_bytes(port, "/v1/authority/validate", b"{}", h9)
        controls["09_strict_json_content_type_415"] = {"passed": c9 == 415, "neg_status": c9}

        # 10. Duplicate JSON key rejection -> 400
        c10, _, _ = _http_post_bytes(port, "/v1/authority/validate", b'{"requested_energy_j":1,"requested_energy_j":2}', _auth_hdr(ActionType.AUTHORITY_MANIFEST))
        controls["10_duplicate_json_key_rejected"] = {"passed": c10 == 400, "neg_status": c10}

        # 11. Max JSON nesting depth (boundary 32 ok vs 33/40 rejected)
        from zkaedi_tetrakrator_api import MAX_JSON_DEPTH, parse_strict_json_object
        bound_ok = isinstance(parse_strict_json_object(_nested_json(MAX_JSON_DEPTH)), dict)
        over_rejected = False
        try:
            parse_strict_json_object(_nested_json(MAX_JSON_DEPTH + 1))
        except ValueError:
            over_rejected = True
        h11 = _auth_hdr(ActionType.READ_EVIDENCE, subject="c11_deep")
        c11_deep, _, _ = _http_post_bytes(port, "/v1/tensor/validate", _nested_json(MAX_JSON_DEPTH + 8).encode("utf-8"), h11)
        c11_bound, _, _ = _http_post_bytes(port, "/v1/authority/validate", b'{"requested_energy_j":1.0}', _auth_hdr(ActionType.AUTHORITY_MANIFEST, subject="c11_pos"))
        controls["11_max_json_nesting_depth_rejected"] = {
            "passed": bound_ok and over_rejected and c11_deep == 400 and c11_bound == 200,
            "neg_status": c11_deep,
            "pos_status": c11_bound,
            "max_depth_boundary_ok": bound_ok,
        }

        # 12. Non-finite JSON numeric rejection -> 400
        c12_nan, _, _ = _http_post_bytes(port, "/v1/authority/validate", b'{"requested_energy_j":NaN}', _auth_hdr(ActionType.AUTHORITY_MANIFEST))
        c12_inf, _, _ = _http_post_bytes(port, "/v1/authority/validate", b'{"requested_latency_ms":Infinity}', _auth_hdr(ActionType.AUTHORITY_MANIFEST))
        controls["12_non_finite_numeric_rejected"] = {"passed": c12_nan == 400 and c12_inf == 400, "nan": c12_nan, "inf": c12_inf}

        # 13. Schema & unknown field + prototype key rejection -> 400
        c13_unk, _, _ = _http_post_bytes(port, "/v1/authority/validate", b'{"rogue_field":true}', _auth_hdr(ActionType.AUTHORITY_MANIFEST))
        c13_proto, _, _ = _http_post_bytes(port, "/v1/authority/validate", b'{"__proto__":1}', _auth_hdr(ActionType.AUTHORITY_MANIFEST))
        controls["13_schema_and_unknown_field_rejected"] = {"passed": c13_unk == 400 and c13_proto == 400, "unk": c13_unk, "proto": c13_proto}

        # 14. Oversized body (> MAX_REQUEST_BODY_BYTES) -> 413
        h14 = _auth_hdr(ActionType.AUTHORITY_MANIFEST)
        over_req = (
            f"POST /v1/authority/validate HTTP/1.1\r\n"
            f"Host: 127.0.0.1:{port}\r\n"
            f"Content-Type: application/json\r\n"
            f"Content-Length: {MAX_REQUEST_BODY_BYTES + 1}\r\n"
            f"Connection: close\r\n\r\n{{}}"
        ).encode("utf-8")
        c14, _, _ = _raw_exchange(port, over_req, half_close=True)
        controls["14_oversized_body_413_rejected"] = {"passed": c14 == 413, "neg_status": c14}

        # 15. Bounded concurrent connections -> 503 + recovery
        held = 0
        while srv.inflight_sem.acquire(blocking=False):
            held += 1
        try:
            c15_503, _, _ = _http_post_bytes(port, "/v1/authority/validate", b"{}", _auth_hdr(ActionType.AUTHORITY_MANIFEST, subject="sem_t"))
        finally:
            for _ in range(held):
                srv.inflight_sem.release()
        c15_rec, _, _ = _http_post_bytes(port, "/v1/authority/validate", b"{}", _auth_hdr(ActionType.AUTHORITY_MANIFEST, subject="sem_t"))
        controls["15_bounded_concurrency_503_and_recovery"] = {"passed": c15_503 == 503 and c15_rec == 200, "saturated": c15_503, "recovered": c15_rec}

        # 16. Rate limiting 429 & isolation recovery on fresh subject
        h16 = _auth_hdr(ActionType.AUTHORITY_MANIFEST, subject="rl_burst_subj")
        h16["X-Zkaedi-Rate-Cost"] = "26.0"
        c16_429, _, _ = _http_post_bytes(port, "/v1/authority/validate", b"{}", h16)
        c16_rec, _, _ = _http_post_bytes(port, "/v1/authority/validate", b"{}", _auth_hdr(ActionType.AUTHORITY_MANIFEST, subject="rl_clean_subj"))
        controls["16_rate_limiting_429_and_isolation"] = {"passed": c16_429 == 429 and c16_rec == 200, "limited": c16_429, "other_subject": c16_rec}

        # 17. Secret redaction in HTTP error payloads & security response headers
        fake_gh = ("gh" + "p_") + ("A1b2C3d4E5" * 2)
        c17, h17_resp, body17 = _http_post_bytes(
            port,
            "/v1/authority/validate",
            json.dumps({fake_gh: 1}).encode("utf-8"),
            _auth_hdr(ActionType.AUTHORITY_MANIFEST, subject="redact_subj"),
        )
        hdrs_ok = (
            h17_resp.get("x-content-type-options") == "nosniff"
            and h17_resp.get("x-frame-options") == "DENY"
            and h17_resp.get("referrer-policy") == "no-referrer"
            and h17_resp.get("content-security-policy") == "default-src 'none'"
        )
        red_ok = (c17 == 400) and (fake_gh not in body17) and ("[REDACTED_GH_TOKEN]" in body17) and ("REDACTED" in redact_secrets("a" * 32))
        controls["17_secret_redaction_and_sec_headers"] = {"passed": hdrs_ok and red_ok, "status": c17, "headers_ok": hdrs_ok}

        # 18. Fail-closed verification under `python -O -B`
        py_o_script = (
            "import sys\n"
            "from zkaedi_tetrakrator_api import parse_strict_json_object, validate_route_body_schema, validate_requested_backend\n"
            "for fn in (\n"
            "    lambda: parse_strict_json_object('{\"a\":1,\"a\":2}'),\n"
            "    lambda: parse_strict_json_object('{\"x\":NaN}'),\n"
            "    lambda: validate_route_body_schema('/v1/authority/validate', {'rogue': 1}),\n"
            "    lambda: validate_requested_backend('xdna2_npu_vitisai'),\n"
            "):\n"
            "    threw = False\n"
            "    try:\n"
            "        fn()\n"
            "    except ValueError:\n"
            "        threw = True\n"
            "    if not threw:\n"
            "        raise SystemExit(2)\n"
            "print('OPT_O_OK')\n"
        )
        p_opt = subprocess.run(
            [sys.executable, "-O", "-B", "-"],
            input=py_o_script,
            cwd=str(TOOLS_DIR),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=20,
        )
        c18_ok = (p_opt.returncode == 0) and ("OPT_O_OK" in p_opt.stdout)
        controls["18_fail_closed_under_python_O"] = {"passed": c18_ok, "returncode": p_opt.returncode}
    finally:
        srv.shutdown()
        srv.server_close()

    passed_count = sum(1 for v in controls.values() if v.get("passed"))
    rep = {
        "protocol": "ZKAEDI-APODOSIS-TARTARUS-V-V1",
        "generated_at": _now_utc(),
        "passed": passed_count == len(controls) and len(controls) >= 18,
        "controls_passed": passed_count,
        "controls_total": len(controls),
        "controls": controls,
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    if out_report is not None:
        _atomic_write_json(Path(out_report).resolve(), rep)
    return rep


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI APODOSIS TARTARUS V HTTP Containment Suite")
    parser.add_argument(
        "--out-report",
        default=str(REPO_ROOT / "reports" / "APODOSIS_RELEASE" / "TARTARUS_V_HTTP_SECURITY_REPORT.json"),
    )
    args = parser.parse_args()
    rep = run_tartarus_v_suite(out_report=Path(args.out_report))
    print(json.dumps({"passed": rep["passed"], "controls": f"{rep['controls_passed']}/{rep['controls_total']}", "elapsed_s": rep["elapsed_s"]}, indent=2))
    if not rep["passed"]:
        for k, v in rep["controls"].items():
            if not v.get("passed"):
                print("FAILED_CONTROL:", k, v)
    return 0 if rep["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
