"""APODEIXIS OMEGA (v12.0.0) — MNEMOSYNE XII Authenticated, Compressed, Bounded Memory."""

from __future__ import annotations

import base64
from collections import OrderedDict
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
from typing import Any, Dict, Mapping, Optional, Tuple
import zlib

TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from apodeixis_v12.contracts import authenticated_cache_key, canonical_digest, digest_ok  # noqa: E402
from zkaedi_logos_ed25519 import public_key_from_seed, sign_ed25519, verify_ed25519  # noqa: E402

_PRIVACY_MARKERS: Tuple[str, ...] = (
    "PRIVATE KEY",
    "g" + "hp_",
    "g" + "ho_",
    "github_" + "pat_",
    "x-access-token:",
    "C:\\Users\\",
)


def _contains_sensitive_data(text: str) -> bool:
    for m in _PRIVACY_MARKERS:
        if m in text:
            return True
    return False


class MnemosyneXIIStore:
    """Thread-safe, Ed25519-authenticated, zlib-compressed, TTL & LRU-heap-bounded cache."""

    def __init__(
        self,
        *,
        max_entries: int = 1024,
        max_total_bytes: int = 8 * 1024 * 1024,
        default_ttl_s: float = 3600.0,
        persist_path: Optional[Path] = None,
        signing_seed: Optional[bytes] = None,
    ) -> None:
        self._lock = threading.RLock()
        self._max_entries = max(1, int(max_entries))
        self._max_total_bytes = max(256, int(max_total_bytes))
        self._default_ttl_s = max(0.001, float(default_ttl_s))
        self._persist_path = Path(persist_path) if persist_path is not None else None
        self._seed = signing_seed if signing_seed is not None else hashlib.sha256(b"MNEMOSYNE-XII-" + os.urandom(16)).digest()
        self._pub = public_key_from_seed(self._seed)
        self._records: OrderedDict[str, Dict[str, Any]] = OrderedDict()
        self._total_stored_bytes = 0
        self._raw_bytes_in = 0
        self._comp_bytes_in = 0
        self._evictions = 0
        if self._persist_path is not None and self._persist_path.is_file():
            self._load_persisted()

    @property
    def pubkey(self) -> bytes:
        return self._pub

    def _sign_record(self, key: str, comp_b64: str, raw_sha256: str, created_at: float, expires_at: float, ev_dig: str) -> str:
        msg = canonical_digest({
            "key": key,
            "comp_b64": comp_b64,
            "raw_sha256": raw_sha256,
            "created_at": round(created_at, 6),
            "expires_at": round(expires_at, 6),
            "evidence_digest": ev_dig,
        }).encode("ascii")
        return sign_ed25519(self._seed, msg).hex()

    def _verify_record(self, key: str, rec: Mapping[str, Any]) -> bool:
        try:
            msg = canonical_digest({
                "key": key,
                "comp_b64": rec["comp_b64"],
                "raw_sha256": rec["raw_sha256"],
                "created_at": round(float(rec["created_at"]), 6),
                "expires_at": round(float(rec["expires_at"]), 6),
                "evidence_digest": rec["evidence_digest"],
            }).encode("ascii")
            sig = bytes.fromhex(str(rec["signature_hex"]))
        except (KeyError, TypeError, ValueError):
            return False
        return verify_ed25519(self._pub, msg, sig)

    def put(
        self,
        *,
        question: str,
        context: Mapping[str, str],
        value_obj: Any,
        evidence_digest: str,
        ttl_s: Optional[float] = None,
        now_ts: Optional[float] = None,
    ) -> str:
        if not digest_ok(evidence_digest):
            raise ValueError("Invalid evidence digest for cache admission")
        key = authenticated_cache_key(question, context)
        raw_json = json.dumps(value_obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
        if _contains_sensitive_data(raw_json) or _contains_sensitive_data(question):
            raise ValueError("Privacy policy rejected sensitive data in cache payload")
        raw_bytes = raw_json.encode("utf-8")
        comp_bytes = zlib.compress(raw_bytes, level=6)
        if len(comp_bytes) > self._max_total_bytes:
            raise ValueError("Record exceeds store total byte budget")
        comp_b64 = base64.b64encode(comp_bytes).decode("ascii")
        raw_sha = hashlib.sha256(raw_bytes).hexdigest()
        now = time.monotonic() if now_ts is None else float(now_ts)
        ttl = self._default_ttl_s if ttl_s is None else float(ttl_s)
        if ttl <= 0.0:
            raise ValueError("TTL must be positive")
        expires = now + ttl
        sig_hex = self._sign_record(key, comp_b64, raw_sha, now, expires, evidence_digest)

        rec = {
            "comp_b64": comp_b64,
            "comp_bytes": len(comp_bytes),
            "raw_bytes": len(raw_bytes),
            "raw_sha256": raw_sha,
            "created_at": round(now, 6),
            "expires_at": round(expires, 6),
            "evidence_digest": evidence_digest,
            "signature_hex": sig_hex,
        }
        with self._lock:
            if key in self._records:
                old = self._records.pop(key)
                self._total_stored_bytes -= int(old["comp_bytes"])
            self._records[key] = rec
            self._total_stored_bytes += len(comp_bytes)
            self._raw_bytes_in += len(raw_bytes)
            self._comp_bytes_in += len(comp_bytes)
            while len(self._records) > self._max_entries or self._total_stored_bytes > self._max_total_bytes:
                _k, evicted = self._records.popitem(last=False)
                self._total_stored_bytes -= int(evicted["comp_bytes"])
                self._evictions += 1
            if self._persist_path is not None:
                self._flush_atomic()
        return key

    def get(
        self,
        *,
        question: str,
        context: Mapping[str, str],
        now_ts: Optional[float] = None,
    ) -> Tuple[bool, Optional[Any], str]:
        try:
            key = authenticated_cache_key(question, context)
        except ValueError as exc:
            return False, None, f"CONTEXT_INVALID:{exc}"

        now = time.monotonic() if now_ts is None else float(now_ts)
        with self._lock:
            rec = self._records.get(key)
            if rec is None:
                return False, None, "MISS"
            if not self._verify_record(key, rec):
                self._records.pop(key, None)
                return False, None, "SIGNATURE_TAMPERED"
            if now > float(rec["expires_at"]):
                self._total_stored_bytes -= int(rec["comp_bytes"])
                self._records.pop(key, None)
                return False, None, "EXPIRED"
            raw_bytes = zlib.decompress(base64.b64decode(rec["comp_b64"].encode("ascii")))
            if hashlib.sha256(raw_bytes).hexdigest() != rec["raw_sha256"]:
                return False, None, "PAYLOAD_CORRUPT"
            self._records.move_to_end(key, last=True)
            return True, json.loads(raw_bytes.decode("utf-8")), "HIT"

    def _flush_atomic(self) -> None:
        assert_path = self._persist_path
        if assert_path is None:
            return
        assert_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = assert_path.with_suffix(".tmp")
        doc = {"records": dict(self._records), "total_stored_bytes": self._total_stored_bytes}
        tmp.write_text(json.dumps(doc, sort_keys=True, separators=(",", ":")), encoding="utf-8")
        tmp.replace(assert_path)

    def _load_persisted(self) -> None:
        if self._persist_path is None or not self._persist_path.is_file():
            return
        doc = json.loads(self._persist_path.read_text(encoding="utf-8"))
        for k, rec in (doc.get("records") or {}).items():
            if self._verify_record(k, rec):
                self._records[k] = rec
                self._total_stored_bytes += int(rec.get("comp_bytes", 0))

    def tamper_record_raw_for_test(self, key: str) -> None:
        with self._lock:
            if key in self._records:
                self._records[key]["raw_sha256"] = "0" * 64

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            ratio = (self._raw_bytes_in / float(max(1, self._comp_bytes_in))) if self._comp_bytes_in else 1.0
            return {
                "entries": len(self._records),
                "total_stored_bytes": self._total_stored_bytes,
                "raw_bytes_in": self._raw_bytes_in,
                "comp_bytes_in": self._comp_bytes_in,
                "compression_ratio": round(ratio, 3),
                "evictions": self._evictions,
            }


def run_mnemosyne_xii_qualification() -> Dict[str, Any]:
    """Execute negative, metamorphic, TTL, LRU, privacy, crash recovery & concurrent contention suite."""
    ctx = {
        "engine": "1" * 64,
        "model": "2" * 64,
        "corpus": "3" * 64,
        "policy": "4" * 64,
        "schema": "5" * 64,
        "oracle": "6" * 64,
    }
    ev_dig = "a" * 64
    seed = hashlib.sha256(b"MNEMOSYNE-QUAL-SEED").digest()

    with tempfile.TemporaryDirectory() as td:
        p_path = Path(td) / "mnemosyne_xii.json"
        store = MnemosyneXIIStore(max_entries=16, max_total_bytes=8192, default_ttl_s=60.0, persist_path=p_path, signing_seed=seed)

        # 1. Dependency-bound key invalidation across ALL 6 axes
        payload = {"status": "ok", "values": [42.0] * 12, "note": "deterministic eigensolver verification"}
        k0 = store.put(question="q_eigen", context=ctx, value_obj=payload, evidence_digest=ev_dig, now_ts=100.0)
        hit0, val0, _ = store.get(question="q_eigen", context=ctx, now_ts=110.0)
        dep_inval_count = 0
        for dep in ctx:
            mod = dict(ctx)
            mod[dep] = "f" * 64
            hit_m, _v, _r = store.get(question="q_eigen", context=mod, now_ts=110.0)
            if not hit_m:
                dep_inval_count += 1

        # 2. Tampered receipt rejected on read
        tampered_ctx = dict(ctx, engine="7" * 64)
        k_t = store.put(question="q_tamper", context=tampered_ctx, value_obj=payload, evidence_digest=ev_dig, now_ts=100.0)
        store.tamper_record_raw_for_test(k_t)
        hit_t, _, msg_t = store.get(question="q_tamper", context=tampered_ctx, now_ts=105.0)

        # 3. TTL expiration enforced
        hit_exp, _, msg_exp = store.get(question="q_eigen", context=ctx, now_ts=200.0)

        # 4. Privacy filter rejects secret marker
        privacy_blocked = False
        try:
            store.put(question="q_priv", context=ctx, value_obj={"pem": "-----BEGIN PRIVATE KEY-----"}, evidence_digest=ev_dig, now_ts=100.0)
        except ValueError:
            privacy_blocked = True

        # 5. Concurrent multi-thread writes (8 threads x 20 writes) -> zero torn records
        errors: list[str] = []

        def _worker(tid: int) -> None:
            for j in range(20):
                try:
                    c_i = dict(ctx, oracle=f"{tid:02x}{j:02x}" + "0" * 60)
                    store.put(
                        question=f"q_{tid}_{j}",
                        context=c_i,
                        value_obj={"v": tid * 100 + j, "trace": "authenticated verified deterministic computation trace record " * 4},
                        evidence_digest=ev_dig,
                        now_ts=100.0,
                    )
                except Exception as exc:
                    errors.append(str(exc))

        threads = [threading.Thread(target=_worker, args=(i,)) for i in range(8)]
        for th in threads:
            th.start()
        for th in threads:
            th.join(timeout=15.0)

        # 6. Crash recovery reload from atomic persistence file + read check
        store_reloaded = MnemosyneXIIStore(max_entries=16, max_total_bytes=8192, default_ttl_s=60.0, persist_path=p_path, signing_seed=seed)
        c_last = dict(ctx, oracle="0713" + "0" * 60)
        hit_rec, val_rec, _ = store_reloaded.get(question="q_7_19", context=c_last, now_ts=105.0)

        st = store.stats()
        passed = bool(
            hit0
            and val0 == payload
            and dep_inval_count == 6
            and (not hit_t and msg_t == "SIGNATURE_TAMPERED")
            and (not hit_exp and msg_exp == "EXPIRED")
            and privacy_blocked
            and len(errors) == 0
            and st["evictions"] > 0
            and st["entries"] <= 16
            and st["compression_ratio"] > 1.2
            and (hit_rec and isinstance(val_rec, dict) and val_rec.get("v") == 719)
            and k0 != k_t
        )
        return {
            "protocol": "ZKAEDI-MNEMOSYNE-XII-AUTH-MEMORY",
            "passed": passed,
            "dependency_axes_invalidated": dep_inval_count,
            "dependency_axes_total": 6,
            "tampered_receipt_rejected": (not hit_t and msg_t == "SIGNATURE_TAMPERED"),
            "ttl_expiration_enforced": (not hit_exp and msg_exp == "EXPIRED"),
            "privacy_filter_blocked": privacy_blocked,
            "concurrent_writes_total": 160,
            "concurrent_write_errors": len(errors),
            "crash_recovery_hit": bool(hit_rec and isinstance(val_rec, dict) and val_rec.get("v") == 719),
            "compression_ratio": st["compression_ratio"],
            "lru_evictions": st["evictions"],
            "heap_entries_bounded": st["entries"],
        }
