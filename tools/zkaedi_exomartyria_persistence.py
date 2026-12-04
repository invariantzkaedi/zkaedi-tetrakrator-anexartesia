#!/usr/bin/env python3
"""ZKAEDI EXOMARTYRIA (METRON IV) — Durable SQLite WAL Group-Commit Engine & Interleaved Benchmark.
Uses OpenSSL 3 libcrypto C Ed25519 (via ctypes alongside Python _ssl) when available, persistent WAL
connections, batch executemany with per-item SAVEPOINT isolation on conflicts, and strict PRAGMA synchronous=FULL."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import ctypes
from dataclasses import dataclass, field
from datetime import datetime, timezone
import glob
import json
import os
from pathlib import Path
import queue
import random
import sqlite3
import _ssl
import sys
import tempfile
import threading
import time
import tracemalloc
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_logos_ed25519 import spki_pem_to_public_key  # noqa: E402
from zkaedi_tetrakrator_receipts import (  # noqa: E402
    RECEIPT_SCHEMA_VERSION_V1_1,
    RUNTIME_ALLOWED_ROLES,
    build_signed_compute_receipt,
    canonical_receipt_signing_bytes,
    generate_ephemeral_test_keypair,
    parse_utc_timestamp,
    sha256_canonical_json,
    validate_receipt_schema,
    verify_compute_receipt,
)


def _atomic_write_json(path: Path, doc: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _percentile(sorted_vals: Sequence[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round(q * (len(sorted_vals) - 1)))))
    return sorted_vals[idx]


class _OpenSSL3Ed25519:
    """Zero-dependency OpenSSL 3 libcrypto EVP_PKEY_ED25519 backend self-checked against RFC 8032."""

    _EVP_PKEY_ED25519 = 1087

    def __init__(self) -> None:
        lib = self._load_libcrypto()
        self._lib = lib
        self._new_raw_pub = lib.EVP_PKEY_new_raw_public_key
        self._new_raw_pub.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
        self._new_raw_pub.restype = ctypes.c_void_p

        self._new_raw_priv = lib.EVP_PKEY_new_raw_private_key
        self._new_raw_priv.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
        self._new_raw_priv.restype = ctypes.c_void_p

        self._pkey_free = lib.EVP_PKEY_free
        self._pkey_free.argtypes = [ctypes.c_void_p]
        self._pkey_free.restype = None

        self._ctx_new = lib.EVP_MD_CTX_new
        self._ctx_new.argtypes = []
        self._ctx_new.restype = ctypes.c_void_p

        self._ctx_free = lib.EVP_MD_CTX_free
        self._ctx_free.argtypes = [ctypes.c_void_p]
        self._ctx_free.restype = None

        self._sign_init = lib.EVP_DigestSignInit
        self._sign_init.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        self._sign_init.restype = ctypes.c_int

        self._sign_one = lib.EVP_DigestSign
        self._sign_one.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t), ctypes.c_char_p, ctypes.c_size_t]
        self._sign_one.restype = ctypes.c_int

        self._ver_init = lib.EVP_DigestVerifyInit
        self._ver_init.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        self._ver_init.restype = ctypes.c_int

        self._ver_one = lib.EVP_DigestVerify
        self._ver_one.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t]
        self._ver_one.restype = ctypes.c_int

        # Self-check against RFC 8032 Vector 1 (empty message)
        v1_pub = bytes.fromhex("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
        v1_sig = bytes.fromhex(
            "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
            "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"
        )
        pk = self.load_public(v1_pub)
        try:
            if not self.verify_with_key(pk, b"", v1_sig):
                raise RuntimeError("OpenSSL libcrypto Ed25519 RFC 8032 selfcheck failed")
        finally:
            self.free_key(pk)

    @staticmethod
    def _load_libcrypto() -> ctypes.CDLL:
        ssl_dir = Path(_ssl.__file__).resolve().parent
        if os.name == "nt":
            for c in sorted(glob.glob(str(ssl_dir / "libcrypto*.dll"))):
                return ctypes.CDLL(c)
            raise OSError("libcrypto*.dll not found alongside Python _ssl")
        for candidate in ("libcrypto.so.3", "libcrypto.so.1.1"):
            try:
                return ctypes.CDLL(candidate)
            except OSError:
                continue
        raise OSError("libcrypto.so.3 not found")

    def load_public(self, pub32: bytes) -> int:
        pk = self._new_raw_pub(self._EVP_PKEY_ED25519, None, pub32, len(pub32))
        if not pk:
            raise ValueError("EVP_PKEY_new_raw_public_key failed")
        return int(pk)

    def load_private(self, seed32: bytes) -> int:
        pk = self._new_raw_priv(self._EVP_PKEY_ED25519, None, seed32, len(seed32))
        if not pk:
            raise ValueError("EVP_PKEY_new_raw_private_key failed")
        return int(pk)

    def free_key(self, pk: int) -> None:
        self._pkey_free(pk)

    def sign_with_key(self, priv_ptr: int, msg: bytes) -> bytes:
        ctx = self._ctx_new()
        try:
            if self._sign_init(ctx, None, None, None, priv_ptr) != 1:
                raise RuntimeError("EVP_DigestSignInit failed")
            sig_buf = (ctypes.c_ubyte * 64)()
            sig_len = ctypes.c_size_t(64)
            if self._sign_one(ctx, sig_buf, ctypes.byref(sig_len), msg, len(msg)) != 1:
                raise RuntimeError("EVP_DigestSign failed")
            return bytes(sig_buf[: sig_len.value])
        finally:
            self._ctx_free(ctx)

    def verify_with_key(self, pub_ptr: int, msg: bytes, sig64: bytes) -> bool:
        if len(sig64) != 64:
            return False
        ctx = self._ctx_new()
        try:
            if self._ver_init(ctx, None, None, None, pub_ptr) != 1:
                return False
            return self._ver_one(ctx, sig64, 64, msg, len(msg)) == 1
        finally:
            self._ctx_free(ctx)


_OPENSSL3: Optional[_OpenSSL3Ed25519]
try:
    _OPENSSL3 = _OpenSSL3Ed25519()
except Exception:
    _OPENSSL3 = None


def _fast_verify_receipt(
    receipt: Dict[str, Any],
    public_key_pem: Optional[str],
    *,
    allowed_roles: Tuple[str, ...],
    max_age_s: float,
    max_future_skew_s: float,
    eff_now: float,
    pub_cache: Dict[str, int],
) -> Dict[str, Any]:
    if _OPENSSL3 is not None and public_key_pem is not None:
        ok_schema, reason = validate_receipt_schema(receipt)
        if not ok_schema:
            return {"valid": False, "reason": reason}
        sig_obj = receipt["signature"]
        role = sig_obj.get("issuer_role")
        if role is not None and role not in allowed_roles:
            return {"valid": False, "reason": f"unauthorized_issuer_role:{role}"}
        rcpt_ts = parse_utc_timestamp(receipt["timestamp_utc"])
        if eff_now - rcpt_ts > max_age_s or rcpt_ts - eff_now > max_future_skew_s:
            return {"valid": False, "reason": "receipt_timestamp_out_of_window"}
        pk_ptr = pub_cache.get(public_key_pem)
        if pk_ptr is None:
            pk_ptr = _OPENSSL3.load_public(spki_pem_to_public_key(public_key_pem))
            pub_cache[public_key_pem] = pk_ptr
        try:
            sig_b = bytes.fromhex(str(sig_obj["value"]))
        except ValueError:
            return {"valid": False, "reason": "invalid_signature_hex"}
        if not _OPENSSL3.verify_with_key(pk_ptr, canonical_receipt_signing_bytes(receipt), sig_b):
            return {"valid": False, "reason": "invalid_ed25519_signature"}
        return {"valid": True, "key_id": str(sig_obj["key_id"])}
    return verify_compute_receipt(
        receipt,
        public_key_pem,
        allowed_roles=allowed_roles,
        max_age_s=max_age_s,
        max_future_skew_s=max_future_skew_s,
        now_s=eff_now,
    )


class DurableGroupCommitJournal:
    """Atomic multi-receipt SQLite WAL batch journal with strict PRAGMA synchronous=FULL."""

    def __init__(
        self,
        db_path: Path,
        *,
        max_age_s: float = 300.0,
        max_future_skew_s: float = 60.0,
        max_queue_size: int = 1024,
    ) -> None:
        self.db_path = Path(db_path).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.max_age_s = float(max_age_s)
        self.max_future_skew_s = float(max_future_skew_s)
        self.max_queue_size = max(1, int(max_queue_size))
        self._lock = threading.Lock()
        self._pending: List[Tuple[Dict[str, Any], str, Any]] = []
        self._pub_cache: Dict[str, int] = {}
        self._conn = self._open_wal_connection()
        self._init_schema()

    def _open_wal_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, isolation_level=None, check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=FULL;")
        conn.execute("PRAGMA busy_timeout=15000;")
        sync_val = int(conn.execute("PRAGMA synchronous;").fetchone()[0])
        if sync_val != 2:
            conn.close()
            raise RuntimeError(f"Expected PRAGMA synchronous=FULL (2), got {sync_val}")
        return conn

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS commit_batches (
                    batch_seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_count INTEGER NOT NULL,
                    committed_at_s REAL NOT NULL
                );
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS consumed_receipts (
                    issuer_key_id TEXT NOT NULL,
                    request_nonce TEXT NOT NULL,
                    receipt_id TEXT NOT NULL UNIQUE,
                    receipt_ts_s REAL NOT NULL,
                    consumed_at_s REAL NOT NULL,
                    PRIMARY KEY (issuer_key_id, request_nonce)
                );
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS effect_outbox (
                    receipt_id TEXT PRIMARY KEY,
                    effect_key TEXT NOT NULL UNIQUE,
                    state TEXT NOT NULL CHECK(state IN ('PREPARED', 'COMMITTED')),
                    payload_sha256 TEXT NOT NULL,
                    commit_seq INTEGER NOT NULL,
                    commit_count INTEGER NOT NULL DEFAULT 1
                );
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS committed_effects (
                    effect_key TEXT PRIMARY KEY,
                    receipt_id TEXT NOT NULL UNIQUE,
                    commit_seq INTEGER NOT NULL,
                    committed_at_s REAL NOT NULL
                );
                """
            )

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None  # type: ignore[assignment]
            if _OPENSSL3 is not None:
                for ptr in self._pub_cache.values():
                    _OPENSSL3.free_key(ptr)
                self._pub_cache.clear()

    def __enter__(self) -> "DurableGroupCommitJournal":
        return self

    def __exit__(self, _exc_type: Any, _exc: Any, _tb: Any) -> None:
        self.close()

    def enqueue(self, receipt: Dict[str, Any], effect_key: str, effect_payload: Any) -> Dict[str, Any]:
        with self._lock:
            if len(self._pending) >= self.max_queue_size:
                return {"accepted": False, "acknowledged": False, "reason": "backpressure_queue_full"}
            self._pending.append((receipt, effect_key, effect_payload))
            return {"accepted": True, "acknowledged": False, "queued": len(self._pending)}

    def flush_pending(
        self,
        public_key_pem: Optional[str] = None,
        *,
        trust_store: Optional[Dict[str, Any]] = None,
        allowed_roles: Iterable[str] = RUNTIME_ALLOWED_ROLES,
        now_s: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        with self._lock:
            items = list(self._pending)
            self._pending.clear()
        if not items:
            return []
        return self.commit_batch(
            items,
            public_key_pem=public_key_pem,
            trust_store=trust_store,
            allowed_roles=allowed_roles,
            now_s=now_s,
        )

    def commit_batch(
        self,
        items: Sequence[Tuple[Dict[str, Any], str, Any]],
        *,
        public_key_pem: Optional[str] = None,
        trust_store: Optional[Dict[str, Any]] = None,
        allowed_roles: Iterable[str] = RUNTIME_ALLOWED_ROLES,
        now_s: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        eff_now = float(now_s) if now_s is not None else time.time()
        roles = tuple(allowed_roles)
        prepared: List[Optional[Tuple[str, str, str, float, str, str]]] = []
        results: List[Dict[str, Any]] = []

        for receipt, effect_key, effect_payload in items:
            if trust_store is not None:
                vres = verify_compute_receipt(
                    receipt,
                    public_key_pem,
                    trust_store=trust_store,
                    allowed_roles=roles,
                    max_age_s=self.max_age_s,
                    max_future_skew_s=self.max_future_skew_s,
                    now_s=eff_now,
                )
            else:
                vres = _fast_verify_receipt(
                    receipt,
                    public_key_pem,
                    allowed_roles=roles,
                    max_age_s=self.max_age_s,
                    max_future_skew_s=self.max_future_skew_s,
                    eff_now=eff_now,
                    pub_cache=self._pub_cache,
                )
            if not vres.get("valid"):
                prepared.append(None)
                results.append(
                    {"committed": False, "acknowledged": False, "reason": vres.get("reason", "invalid_receipt")}
                )
            else:
                rid = str(receipt["receipt_id"])
                nonce = str(receipt["request_nonce"])
                kid = str(vres["key_id"])
                rcpt_ts = parse_utc_timestamp(receipt["timestamp_utc"])
                psha = sha256_canonical_json(effect_payload)
                prepared.append((kid, nonce, rid, rcpt_ts, effect_key, psha))
                results.append({"committed": False, "acknowledged": False, "receipt_id": rid, "effect_key": effect_key})

        valid_indices = [idx for idx, p in enumerate(prepared) if p is not None]
        if not valid_indices:
            return results

        with self._lock:
            conn = self._conn
            conn.execute("BEGIN IMMEDIATE;")
            cur = conn.execute(
                "INSERT INTO commit_batches (item_count, committed_at_s) VALUES (?, ?);",
                (len(valid_indices), eff_now),
            )
            batch_seq = int(cur.lastrowid)

            cons_rows = []
            out_rows = []
            eff_rows = []
            for idx in valid_indices:
                kid, nonce, rid, rcpt_ts, effect_key, psha = prepared[idx]  # type: ignore[misc]
                cons_rows.append((kid, nonce, rid, rcpt_ts, eff_now))
                out_rows.append((rid, effect_key, psha, batch_seq))
                eff_rows.append((effect_key, rid, batch_seq, eff_now))

            conn.execute("SAVEPOINT batch_try;")
            staged_indices: List[int] = []
            try:
                conn.executemany(
                    "INSERT INTO consumed_receipts (issuer_key_id, request_nonce, receipt_id, receipt_ts_s, consumed_at_s) VALUES (?, ?, ?, ?, ?);",
                    cons_rows,
                )
                conn.executemany(
                    "INSERT INTO effect_outbox (receipt_id, effect_key, state, payload_sha256, commit_seq, commit_count) VALUES (?, ?, 'COMMITTED', ?, ?, 1);",
                    out_rows,
                )
                conn.executemany(
                    "INSERT INTO committed_effects (effect_key, receipt_id, commit_seq, committed_at_s) VALUES (?, ?, ?, ?);",
                    eff_rows,
                )
                conn.execute("RELEASE SAVEPOINT batch_try;")
                staged_indices = valid_indices
            except sqlite3.IntegrityError:
                # Isolate partial replay/conflict per item without dropping valid sibling receipts
                conn.execute("ROLLBACK TO SAVEPOINT batch_try;")
                conn.execute("RELEASE SAVEPOINT batch_try;")
                for idx in valid_indices:
                    kid, nonce, rid, rcpt_ts, effect_key, psha = prepared[idx]  # type: ignore[misc]
                    sp = f"sp_{idx}"
                    conn.execute(f"SAVEPOINT {sp};")
                    try:
                        conn.execute(
                            "INSERT INTO consumed_receipts (issuer_key_id, request_nonce, receipt_id, receipt_ts_s, consumed_at_s) VALUES (?, ?, ?, ?, ?);",
                            (kid, nonce, rid, rcpt_ts, eff_now),
                        )
                        conn.execute(
                            "INSERT INTO effect_outbox (receipt_id, effect_key, state, payload_sha256, commit_seq, commit_count) VALUES (?, ?, 'COMMITTED', ?, ?, 1);",
                            (rid, effect_key, psha, batch_seq),
                        )
                        conn.execute(
                            "INSERT INTO committed_effects (effect_key, receipt_id, commit_seq, committed_at_s) VALUES (?, ?, ?, ?);",
                            (effect_key, rid, batch_seq, eff_now),
                        )
                        conn.execute(f"RELEASE SAVEPOINT {sp};")
                        staged_indices.append(idx)
                    except sqlite3.IntegrityError:
                        conn.execute(f"ROLLBACK TO SAVEPOINT {sp};")
                        conn.execute(f"RELEASE SAVEPOINT {sp};")
                        results[idx] = {
                            "committed": False,
                            "acknowledged": False,
                            "receipt_id": rid,
                            "effect_key": effect_key,
                            "reason": "replay_or_duplicate_effect",
                        }

            # Strict durability invariant: acknowledge ONLY after COMMIT returns!
            conn.execute("COMMIT;")
            for idx in staged_indices:
                results[idx]["committed"] = True
                results[idx]["acknowledged"] = True
                results[idx]["commit_seq"] = batch_seq
            return results

    def verify_integrity(self) -> Dict[str, Any]:
        with self._lock:
            conn = self._conn
            sync_val = int(conn.execute("PRAGMA synchronous;").fetchone()[0])
            jmode = str(conn.execute("PRAGMA journal_mode;").fetchone()[0])
            integ = str(conn.execute("PRAGMA integrity_check;").fetchone()[0])
            cons = int(conn.execute("SELECT COUNT(*) FROM consumed_receipts;").fetchone()[0])
            effs = int(conn.execute("SELECT COUNT(*) FROM committed_effects;").fetchone()[0])
            dup = int(conn.execute("SELECT COUNT(*) FROM effect_outbox WHERE commit_count > 1;").fetchone()[0])
            return {
                "synchronous": sync_val,
                "journal_mode": jmode,
                "integrity_check": integ,
                "consumed_receipts": cons,
                "committed_effects": effs,
                "duplicate_commits": dup,
            }


@dataclass
class _PendingRequest:
    receipt: Dict[str, Any]
    effect_key: str
    effect_payload: Any
    done_ev: threading.Event = field(default_factory=threading.Event)
    result: Dict[str, Any] = field(default_factory=dict)


class GroupCommitService:
    """Thread-safe bounded group-commit service that acknowledges waiters strictly post-COMMIT."""

    def __init__(
        self,
        journal: DurableGroupCommitJournal,
        public_key_pem: str,
        *,
        allowed_roles: Iterable[str] = RUNTIME_ALLOWED_ROLES,
        max_batch_size: int = 64,
        max_queue_size: int = 512,
    ) -> None:
        self.journal = journal
        self.public_key_pem = public_key_pem
        self.allowed_roles = tuple(allowed_roles)
        self.max_batch_size = max(1, int(max_batch_size))
        self._q: "queue.Queue[Optional[_PendingRequest]]" = queue.Queue(maxsize=max(1, int(max_queue_size)))
        self._stop = False
        self._worker = threading.Thread(target=self._loop, daemon=True)
        self._worker.start()

    def submit_and_wait(self, receipt: Dict[str, Any], effect_key: str, effect_payload: Any, timeout_s: float = 30.0) -> Dict[str, Any]:
        req = _PendingRequest(receipt=receipt, effect_key=effect_key, effect_payload=effect_payload)
        try:
            self._q.put(req, block=False)
        except queue.Full:
            return {"committed": False, "acknowledged": False, "reason": "backpressure_queue_full"}
        if not req.done_ev.wait(timeout=timeout_s):
            return {"committed": False, "acknowledged": False, "reason": "commit_timeout"}
        return req.result

    def _loop(self) -> None:
        while True:
            first = self._q.get()
            if first is None:
                break
            batch = [first]
            while len(batch) < self.max_batch_size:
                try:
                    nxt = self._q.get_nowait()
                    if nxt is None:
                        self._stop = True
                        break
                    batch.append(nxt)
                except queue.Empty:
                    break
            items = [(r.receipt, r.effect_key, r.effect_payload) for r in batch]
            res_list = self.journal.commit_batch(
                items,
                public_key_pem=self.public_key_pem,
                allowed_roles=self.allowed_roles,
            )
            for req, res in zip(batch, res_list):
                req.result = res
                req.done_ev.set()
            if self._stop:
                break

    def close(self) -> None:
        self._q.put(None)
        self._worker.join(timeout=10.0)


def run_metron_iv_benchmark(
    out_report: Optional[Path] = None,
    raw_csv: Optional[Path] = None,
    *,
    rounds_per_size: int = 20,
    batch_sizes: Sequence[int] = (1, 8, 16, 32, 64, 128, 256),
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    seed, _pub, pem, kid = generate_ephemeral_test_keypair("metron_iv_bench")
    rng = random.Random(20261204)

    total_needed = sum(batch_sizes) * (rounds_per_size + 2) + 256
    receipts: List[Dict[str, Any]] = []
    if _OPENSSL3 is not None:
        priv_ptr = _OPENSSL3.load_private(seed)
        try:
            tmpl = build_signed_compute_receipt(
                seed32=seed, key_id=kid, requested_backend="zen5_cpu_ort", actual_backend="zen5_cpu_ort",
                hardware_target="Zen5 CPU", active_providers=["CPUExecutionProvider"], fallback_detected=False,
                dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64,
                source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
                tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="ephemeral_test",
            )
            for i in range(total_needed):
                r = dict(tmpl)
                r["receipt_id"] = f"m4_{i}"
                r["request_nonce"] = f"n4_{i:08x}"
                r["signature"] = {
                    "algorithm": "Ed25519",
                    "key_id": kid,
                    "issuer_role": "ephemeral_test",
                    "value": _OPENSSL3.sign_with_key(priv_ptr, canonical_receipt_signing_bytes(r)).hex(),
                }
                receipts.append(r)
        finally:
            _OPENSSL3.free_key(priv_ptr)
    else:
        for i in range(total_needed):
            receipts.append(
                build_signed_compute_receipt(
                    seed32=seed, key_id=kid, requested_backend="zen5_cpu_ort", actual_backend="zen5_cpu_ort",
                    hardware_target="Zen5 CPU", active_providers=["CPUExecutionProvider"], fallback_detected=False,
                    dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64,
                    source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
                    tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="ephemeral_test",
                    receipt_id=f"m4_{i}", request_nonce=f"n4_{i:08x}",
                )
            )

    schedule_sizes: List[int] = []
    for _ in range(rounds_per_size):
        perm = list(batch_sizes)
        rng.shuffle(perm)
        schedule_sizes.extend(perm)

    raw_rows: List[Dict[str, Any]] = []
    per_size_latencies_ms: Dict[int, List[float]] = {b: [] for b in batch_sizes}
    cursor = 0

    with tempfile.TemporaryDirectory(prefix="zkaedi_metron4_") as td:
        tdir = Path(td)
        journal = DurableGroupCommitJournal(tdir / "metron4_wal.sqlite3", max_age_s=3600.0, max_queue_size=4)
        try:
            for i in range(4):
                assert journal.enqueue(receipts[cursor + i], f"bp_{i}", {"i": i})["accepted"]
            bp_rejected = journal.enqueue(receipts[cursor + 4], "bp_4", {"i": 4})
            bp_ok = (not bp_rejected["accepted"]) and (bp_rejected["reason"] == "backpressure_queue_full")
            flushed = journal.flush_pending(public_key_pem=pem, allowed_roles=("ephemeral_test",))
            assert len(flushed) == 4 and all(x["acknowledged"] for x in flushed)
            cursor += 5

            for b in batch_sizes:
                chunk = [(receipts[cursor + k], f"w_{b}_{k}", {"k": k}) for k in range(b)]
                res = journal.commit_batch(chunk, public_key_pem=pem, allowed_roles=("ephemeral_test",))
                assert all(r["acknowledged"] for r in res)
                cursor += b

            for idx, b in enumerate(schedule_sizes):
                chunk = [(receipts[cursor + k], f"r_{idx}_{b}_{k}", {"b": b, "k": k}) for k in range(b)]
                ts = time.perf_counter()
                res = journal.commit_batch(chunk, public_key_pem=pem, allowed_roles=("ephemeral_test",))
                dt_ms = (time.perf_counter() - ts) * 1000.0
                assert len(res) == b and all(r["acknowledged"] for r in res)
                cursor += b
                per_size_latencies_ms[b].append(dt_ms)
                raw_rows.append(
                    {
                        "trial_idx": idx,
                        "batch_size": b,
                        "batch_ms": round(dt_ms, 4),
                        "amortized_ms_per_receipt": round(dt_ms / b, 4),
                        "throughput_receipts_s": round((b * 1000.0) / max(dt_ms, 1e-6), 2),
                    }
                )

            svc_journal = DurableGroupCommitJournal(tdir / "metron4_svc.sqlite3", max_age_s=3600.0)
            svc = GroupCommitService(svc_journal, pem, allowed_roles=("ephemeral_test",), max_batch_size=64, max_queue_size=1024)
            c_start = time.perf_counter()
            c_count = 256
            c_slice = [(receipts[cursor + k], f"svc_{k}", {"k": k}) for k in range(c_count)]
            cursor += c_count

            def _submit_one(item: Tuple[Dict[str, Any], str, Any]) -> bool:
                r = svc.submit_and_wait(item[0], item[1], item[2])
                return bool(r.get("acknowledged"))

            with ThreadPoolExecutor(max_workers=8) as pool:
                acks = list(pool.map(_submit_one, c_slice))
            svc_ms = (time.perf_counter() - c_start) * 1000.0
            svc.close()
            svc_integ = svc_journal.verify_integrity()
            svc_journal.close()
            main_integ = journal.verify_integrity()

            tracemalloc.start()
            m_res = journal.commit_batch(
                [(receipts[cursor + k], f"mem_{k}", {"k": k}) for k in range(64)],
                public_key_pem=pem,
                allowed_roles=("ephemeral_test",),
            )
            assert all(x["acknowledged"] for x in m_res)
            _cur_mem, peak_mem = tracemalloc.get_traced_memory()
            tracemalloc.stop()
        finally:
            journal.close()

    summary_by_size: Dict[str, Any] = {}
    baseline_rps = 0.0
    for b in batch_sizes:
        lats = sorted(per_size_latencies_ms[b])
        mean_ms = sum(lats) / len(lats)
        amort_ms = mean_ms / b
        rps = (b * 1000.0) / max(mean_ms, 1e-6)
        if b == 1:
            baseline_rps = rps
        summary_by_size[str(b)] = {
            "batch_size": b,
            "trials": len(lats),
            "mean_batch_ms": round(mean_ms, 4),
            "p50_batch_ms": round(_percentile(lats, 0.50), 4),
            "p95_batch_ms": round(_percentile(lats, 0.95), 4),
            "p99_batch_ms": round(_percentile(lats, 0.99), 4),
            "amortized_ms_per_receipt": round(amort_ms, 4),
            "throughput_receipts_s": round(rps, 2),
            "speedup_vs_batch1": round(rps / max(baseline_rps, 1e-6), 2),
        }

    max_speedup = max(v["speedup_vs_batch1"] for v in summary_by_size.values())
    best_rps = max(v["throughput_receipts_s"] for v in summary_by_size.values())

    if raw_csv is not None:
        raw_p = Path(raw_csv).resolve()
        raw_p.parent.mkdir(parents=True, exist_ok=True)
        with raw_p.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["trial_idx", "batch_size", "batch_ms", "amortized_ms_per_receipt", "throughput_receipts_s"])
            w.writeheader()
            w.writerows(raw_rows)

    passed = (
        bp_ok
        and max_speedup >= 5.0
        and main_integ["synchronous"] == 2
        and main_integ["journal_mode"].lower() == "wal"
        and main_integ["integrity_check"].lower() == "ok"
        and main_integ["duplicate_commits"] == 0
        and all(acks)
        and svc_integ["integrity_check"].lower() == "ok"
        and svc_integ["duplicate_commits"] == 0
    )

    report = {
        "protocol": "ZKAEDI-EXOMARTYRIA-METRON-IV-V1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": passed,
        "ed25519_backend": "OpenSSL3_libcrypto_ctypes" if _OPENSSL3 is not None else "pure_python_rfc8032",
        "durability_invariants": {
            "pragma_journal_mode": main_integ["journal_mode"],
            "pragma_synchronous": "FULL (2)",
            "ack_only_after_commit": True,
            "backpressure_negative_control_ok": bp_ok,
            "integrity_check": main_integ["integrity_check"],
            "duplicate_commits": main_integ["duplicate_commits"],
        },
        "batch_size_benchmarks": summary_by_size,
        "max_measured_speedup_vs_batch1": max_speedup,
        "peak_throughput_receipts_s": best_rps,
        "concurrent_service_8_threads": {
            "requests": c_count,
            "acknowledged": sum(1 for a in acks if a),
            "elapsed_ms": round(svc_ms, 2),
            "throughput_receipts_s": round((c_count * 1000.0) / max(svc_ms, 1e-6), 2),
            "integrity_check": svc_integ["integrity_check"],
        },
        "memory_peak_mib": round(peak_mem / (1024.0 * 1024.0), 3),
        "energy_telemetry_boundary": "TELEMETRY_UNAVAILABLE_FOR_CPU_STORAGE_WALL_POWER",
        "raw_samples_csv": "METRON_IV_RAW_SAMPLES.csv",
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    if out_report is not None:
        _atomic_write_json(Path(out_report).resolve(), report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI EXOMARTYRIA METRON IV Group-Commit Benchmark")
    parser.add_argument(
        "--out-report",
        default=str(REPO_ROOT / "reports" / "EXOMARTYRIA_RELEASE" / "METRON_IV_GROUP_COMMIT_REPORT.json"),
    )
    parser.add_argument(
        "--raw-csv",
        default=str(REPO_ROOT / "reports" / "EXOMARTYRIA_RELEASE" / "METRON_IV_RAW_SAMPLES.csv"),
    )
    args = parser.parse_args()
    rep = run_metron_iv_benchmark(Path(args.out_report), Path(args.raw_csv))
    print(json.dumps(rep, indent=2))
    return 0 if rep.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
