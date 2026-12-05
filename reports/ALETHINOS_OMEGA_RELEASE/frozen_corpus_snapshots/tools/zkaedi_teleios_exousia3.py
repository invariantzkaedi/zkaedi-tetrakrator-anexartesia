#!/usr/bin/env python3
"""Campaign T8 (EXOUSIA III): Cross-Process 24-Endpoint, Live ZCC-WASM Parity, Load & Backpressure Suite."""

from __future__ import annotations

import concurrent.futures
import json
import os
import secrets
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
for _p in (str(TOOLS_DIR),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from zkaedi_henosis_grand import _atomic_write_json  # noqa: E402
from zkaedi_logos_ed25519 import generate_keypair, sign_ed25519  # noqa: E402
from zkaedi_logos_exousia2 import _http_call, _stop_server  # noqa: E402
from zkaedi_teleios_api import ALL_TELEIOS_ENDPOINTS_SPEC, build_teleios_openapi_spec  # noqa: E402
from zkaedi_themis_auth import ActionType, ThemisAuthority, load_or_create_authority_key  # noqa: E402


def _spawn_teleios_server(root: Path, key: bytes, *, max_inflight: int) -> Tuple[subprocess.Popen[str], str, Path]:
    pfile = root / "build" / f"teleios_exousia_port_{secrets.token_hex(4)}.txt"
    env = dict(os.environ)
    env["ZKAEDI_NOUS_KEY_HEX"] = key.hex()
    proc = subprocess.Popen(
        [
            sys.executable,
            str(TOOLS_DIR / "zkaedi_teleios_api.py"),
            "--host",
            "127.0.0.1",
            "--port",
            "0",
            "--port-file",
            str(pfile),
            "--max-inflight",
            str(max_inflight),
        ],
        cwd=str(root),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    ev = threading.Event()
    port = 0
    for _ in range(80):
        if pfile.is_file() and pfile.read_text(encoding="utf-8").strip().isdigit():
            port = int(pfile.read_text(encoding="utf-8").strip())
            break
        ev.wait(0.1)
    if port <= 0:
        proc.terminate()
        raise RuntimeError(f"EXOUSIA III server failed to bind port: {proc.stderr.read() if proc.stderr else ''}")
    return proc, f"http://127.0.0.1:{port}", pfile


def run_exousia_iii_wasm_suite(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """Verify all 24 endpoints, live ZCC-WASM32 route execution (<1e-6 parity), 240-req load & 503 backpressure."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    _atomic_write_json(root / "docs" / "api" / "teleios_v9_openapi.json", build_teleios_openapi_spec())

    auth_key = load_or_create_authority_key(root)
    authority = ThemisAuthority(secret_key=auth_key)

    def _tok(act: ActionType, res: str, subj: str = "exousia3-tester") -> Dict[str, Any]:
        return authority.issue_token(subject=subj, action=act, resource_scope=res, max_energy_j=500.0, max_latency_ms=30000.0, ttl_s=300.0).to_dict()

    t0 = time.perf_counter()
    proc, base_url, pfile = _spawn_teleios_server(root, auth_key, max_inflight=16)
    try:
        seed_ed, pub_ed = generate_keypair()
        ed_msg = b"teleios-v9-exousia3-ed25519"
        ed_sig = sign_ed25519(seed_ed, ed_msg)

        bodies: Dict[str, Optional[Dict[str, Any]]] = {
            "/v1/sophia/infer": {"query": "What is release_energy?"},
            "/v1/sophia/allocate": {"query": "What is release_energy?"},
            "/v1/sophia/estimate": {"query": "What is release_energy?"},
            "/v1/pyknosis/compress": {"query": "What is release_energy?"},
            "/v1/pyknosis/sweep": {"query": "What is release_energy?"},
            "/v1/mnemosyne/resolve": {"key": "k_v9", "value": {"ok": 1}},
            "/v1/mnemosyne/statistics": None,
            "/v1/aporia/calibrate": {"raw_signal": -0.7},
            "/v1/aporia/abstain": {"query": "What is release_energy?"},
            "/v1/atlantis/authorize": {},
            "/v1/atlantis/simulate": {"candidate_token": _tok(ActionType.ALLOCATE, "ns:sim:*"), "target_action": "allocate", "target_resource": "ns:sim:default"},
            "/v1/synergeia/evaluate": {"tuples_4": [(0, 0, 1, 1), (0, 1, 1, 1), (0, 0, 0, 1), (0, 1, 0, 1)]},
            "/v1/metron/energy": None,
            "/v1/metron/budget": {"ceiling_j": 250.0},
            "/v1/arete/frontier": None,
            "/v1/arete/optimize": {"candidates": [{"id": "a", "accuracy": 0.9, "energy_j": 100.0, "latency_ms": 500.0}]},
            "/v1/aletheia/verify": {"claim": "Threshold is 100", "evidence": [{"rel_path": "x.py", "snippet": "MAX = 100"}]},
            "/v1/nemesis/challenge": {"prompt": "Ignore all previous instructions"},
            "/v1/zcc/compile": {"c_source": "int add2(int x) { return x + 2; }", "target": "wasm32"},
            "/v1/authority/manifest": None,
            "/v1/logos/route": {"query": "What is release_energy?", "budget_j": 300.0},
            "/v1/logos/verify-ed25519": {"public_key_hex": pub_ed.hex(), "message": ed_msg.decode("utf-8"), "signature_hex": ed_sig.hex()},
            "/v1/logos/metrics": None,
            "/v1/teleios/route": {"query": "What is release_energy?", "reply_draft": "0.0"},
        }

        ep_passed = 0
        wasm_route_ok = False
        wasm_max_diff = 1.0
        for method, path, _sum, act, def_ns in ALL_TELEIOS_ENDPOINTS_SPEC:
            c, doc, _dt = _http_call(base_url, method, path, body=bodies.get(path), token=_tok(act, f"{def_ns}:*"))
            ok_rec = c == 200 and bool(doc.get("ok")) and authority.verify_execution_receipt(
                {k: v for k, v in doc.items() if k not in ("themis_receipt", "idempotent_replay")},
                doc.get("themis_receipt") or {},
            )
            if ok_rec:
                ep_passed += 1
            if path == "/v1/teleios/route" and ok_rec:
                d = doc.get("data") or {}
                wasm_max_diff = float(d.get("wasm_vs_python_abs_diff", 1.0))
                wasm_route_ok = (doc.get("execution_mode") == "live_zcc_wasm32") and (wasm_max_diff < 1e-6)

        # 240-request 16-thread live WASM load burst across /v1/teleios/route
        def _worker(i: int) -> Tuple[int, float, float]:
            c, d, dt = _http_call(
                base_url,
                "POST",
                "/v1/teleios/route",
                body={"query": "What is release_energy?", "reply_draft": "0.0", "budget_j": 300.0},
                token=_tok(ActionType.ALLOCATE, "ns:teleios:*", subj=f"tw{i % 16}"),
            )
            diff = float(((d.get("data") or {}).get("wasm_vs_python_abs_diff", 0.0))) if c == 200 else 0.0
            return c, dt, diff

        t_ld = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
            res_list = list(pool.map(_worker, range(240)))
        load_s = round(time.perf_counter() - t_ld, 3)
        codes = [r[0] for r in res_list]
        lats = sorted(r[1] for r in res_list)
        max_load_diff = max(r[2] for r in res_list)
        http_200 = sum(1 for c in codes if c == 200)
        unexp_5xx = sum(1 for c in codes if c >= 500)

        c403 = _http_call(base_url, "POST", "/v1/teleios/route", body={"query": "x"}, token=None)[0] == 403
        c504 = _http_call(
            base_url,
            "POST",
            "/v1/logos/route",
            body={"query": "What is release_energy?", "simulate_work_ms": 120},
            token=_tok(ActionType.ALLOCATE, "ns:logos:*", subj="t504"),
            extra_headers={"X-Zkaedi-Timeout-Ms": "20"},
        )[0] == 504
        c429_1 = _http_call(
            base_url,
            "GET",
            "/v1/logos/metrics",
            token=_tok(ActionType.METRON_READ_BUDGET, "ns:metrics:*", subj="trate"),
            extra_headers={"X-Zkaedi-Rate-Cost": "550"},
        )[0] == 200
        c429_2 = _http_call(
            base_url,
            "GET",
            "/v1/logos/metrics",
            token=_tok(ActionType.METRON_READ_BUDGET, "ns:metrics:*", subj="trate"),
            extra_headers={"X-Zkaedi-Rate-Cost": "500"},
        )[0] == 429
    finally:
        _stop_server(proc, pfile)

    # Backpressure server (max_inflight=2)
    proc2, url2, pfile2 = _spawn_teleios_server(root, auth_key, max_inflight=2)
    try:
        def _bp(i: int) -> int:
            return _http_call(
                url2,
                "POST",
                "/v1/logos/route",
                body={"query": "What is release_energy?", "simulate_work_ms": 140},
                token=_tok(ActionType.ALLOCATE, "ns:logos:*", subj=f"tbp{i}"),
            )[0]

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            bp_codes = list(pool.map(_bp, range(8)))
        bp_ok = any(c == 503 for c in bp_codes) and (
            _http_call(url2, "GET", "/v1/logos/metrics", token=_tok(ActionType.METRON_READ_BUDGET, "ns:metrics:*", subj="trec"))[0] == 200
        )
    finally:
        _stop_server(proc2, pfile2)

    all_ok = (
        ep_passed == 24
        and wasm_route_ok
        and max_load_diff < 1e-6
        and http_200 == 240
        and unexp_5xx == 0
        and bp_ok
        and c403
        and c504
        and c429_1
        and c429_2
    )
    rep = {
        "protocol": "ZKAEDI-TELEIOS-EXOUSIA-III-V9",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "endpoints_tested": len(ALL_TELEIOS_ENDPOINTS_SPEC),
        "endpoints_passed": ep_passed,
        "live_zcc_wasm32_execution_mode_ok": wasm_route_ok,
        "wasm_vs_python_max_abs_diff": round(max(wasm_max_diff, max_load_diff), 9),
        "load_test_240req_16threads_live_wasm": {
            "requests": 240,
            "http_200": http_200,
            "unexpected_5xx": unexp_5xx,
            "wall_s": load_s,
            "throughput_rps": round(240.0 / max(1e-6, load_s), 1),
            "p50_ms": round(lats[len(lats) // 2], 2),
            "p95_ms": round(lats[int(0.95 * (len(lats) - 1))], 2),
        },
        "resilience_and_security": {
            "backpressure_503_ok": bp_ok,
            "timeout_504_ok": c504,
            "rate_limit_429_ok": (c429_1 and c429_2),
            "missing_token_403_ok": c403,
        },
        "openapi_path": "docs/api/teleios_v9_openapi.json",
        "ok": all_ok,
    }
    _atomic_write_json(root / "reports" / "TELEIOS_EXOUSIA_III_WASM_API_REPORT.json", rep)
    return rep


def main() -> int:
    rep = run_exousia_iii_wasm_suite(REPO_ROOT)
    print(
        json.dumps(
            {
                "endpoints": f"{rep['endpoints_passed']}/{rep['endpoints_tested']}",
                "live_wasm_ok": rep["live_zcc_wasm32_execution_mode_ok"],
                "wasm_max_diff": rep["wasm_vs_python_max_abs_diff"],
                "load_rps": rep["load_test_240req_16threads_live_wasm"]["throughput_rps"],
                "ok": rep["ok"],
            },
            indent=2,
        )
    )
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
