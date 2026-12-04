#!/usr/bin/env python3
"""ZKAEDI TETRAKRATOR v10.1 (SPHRAGIS + APODEIXIS + MNEMOSYNE):
Separated Signing Authorities, Key Rotation/Revocation, Strict Receipt Schema,
Stateless Public-Key Verification, and SQLite WAL Durable Receipt Consumption."""

from __future__ import annotations

import argparse
from collections import OrderedDict
import concurrent.futures
import hashlib
import json
import math
import os
import secrets
import sqlite3
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

try:
    from zkaedi_henosis_grand import _atomic_write_json  # noqa: E402
except ImportError:
    def _atomic_write_json(path: Path, obj: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(obj, indent=2), encoding="utf-8")
        os.replace(tmp, path)
from zkaedi_logos_ed25519 import (  # noqa: E402
    generate_keypair,
    public_key_from_seed,
    public_key_to_spki_pem,
    sign_ed25519,
    spki_pem_to_public_key,
    verify_ed25519,
)

RECEIPT_SCHEMA_VERSION = "1.0.0"
RECEIPT_SCHEMA_VERSION_V1_1 = "1.1.0"
ALLOWED_SCHEMA_VERSIONS = frozenset({RECEIPT_SCHEMA_VERSION, RECEIPT_SCHEMA_VERSION_V1_1})
RECEIPT_DOMAIN_PREFIX = b"ZKAEDI-TETRAKRATOR-RECEIPT-V1\n"
ATTESTATION_NOTICE = "CRYPTOGRAPHIC_RECEIPT_SIGNATURE_ONLY_NOT_HARDWARE_ATTESTATION"
ATTESTATION_NOTICE_V1_1 = "RUNTIME_OBSERVED_AND_CRYPTOGRAPHIC_SIGNATURE_ONLY_NOT_HARDWARE_ATTESTATION"

ALLOWED_EXECUTION_STATUSES = frozenset(
    {
        "VERIFIED",
        "VERIFIED_NATIVE",
        "VERIFIED_FALLBACK",
        "NOT_SUPPORTED",
        "NOT_TESTED",
        "FAILED",
    }
)
VERIFIED_EXECUTION_STATUSES = frozenset({"VERIFIED", "VERIFIED_NATIVE", "VERIFIED_FALLBACK"})
ALLOWED_SIGNING_ROLES = frozenset({"release", "runtime", "ephemeral_test"})
RUNTIME_ALLOWED_ROLES = frozenset({"runtime", "ephemeral_test"})

REQUIRED_TOP_KEYS: Tuple[str, ...] = (
    "schema_version",
    "receipt_id",
    "request_nonce",
    "timestamp_utc",
    "execution_status",
    "provenance",
    "execution",
    "numerical_contract",
    "economics",
    "governance",
    "signature",
)

RECEIPT_SCHEMA_DOC: Dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "QuadComputeReceipt",
    "version": RECEIPT_SCHEMA_VERSION_V1_1,
    "backward_compatible_versions": [RECEIPT_SCHEMA_VERSION],
    "domain_separation": "ZKAEDI-TETRAKRATOR-RECEIPT-V1",
    "required": list(REQUIRED_TOP_KEYS),
    "execution_status_enum": sorted(ALLOWED_EXECUTION_STATUSES),
    "key_authority_separation": {
        "release": "Manifest & bundle sealing only; prohibited from signing runtime compute receipts.",
        "runtime": "Online EXOUSIA/MCP compute receipts with rotation & revocation via public trust store.",
        "ephemeral_test": "In-memory disposable fixtures for self-tests and authenticated semantic mutations.",
    },
    "assurance_boundary": (
        "Ed25519 signature authenticates receipt contents and binding digests; "
        "runtime observations reflect local ORT/DXGI state and NOT hardware TPM/TEE silicon attestation."
    ),
}


def sha256_canonical_json(obj: Any) -> str:
    encoded = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def canonical_receipt_signing_bytes(receipt_without_sig: Dict[str, Any]) -> bytes:
    payload = {k: v for k, v in receipt_without_sig.items() if k != "signature"}
    canon = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    return RECEIPT_DOMAIN_PREFIX + canon


def _chmod_owner_only(path: Path) -> None:
    try:
        os.chmod(path, 0o600)
    except OSError as exc:
        sys.stderr.write(f"key chmod notice ({path.name}): {exc}\n")


def _load_or_create_keyfile(key_path: Path, pem_path: Optional[Path] = None) -> Tuple[bytes, bytes, str, str]:
    key_path.parent.mkdir(parents=True, exist_ok=True)
    seed: Optional[bytes] = None
    if key_path.is_file():
        raw_hex = key_path.read_text(encoding="utf-8").strip()
        if len(raw_hex) == 64:
            try:
                seed = bytes.fromhex(raw_hex)
            except ValueError:
                seed = None
    if seed is None or len(seed) != 32:
        seed, pub = generate_keypair()
        key_path.write_text(seed.hex() + "\n", encoding="utf-8")
    else:
        pub = public_key_from_seed(seed)
    _chmod_owner_only(key_path)

    pem_text = public_key_to_spki_pem(pub)
    if pem_path is not None:
        pem_path.parent.mkdir(parents=True, exist_ok=True)
        if (not pem_path.is_file()) or pem_path.read_text(encoding="utf-8") != pem_text:
            pem_path.write_text(pem_text, encoding="utf-8")
    key_id = hashlib.sha256(pem_text.encode("utf-8")).hexdigest()[:16]
    return seed, pub, pem_text, key_id


def load_or_create_tetrakrator_keypair(repo_root: Path = REPO_ROOT) -> Tuple[bytes, bytes, str, str]:
    """Legacy v10.0 keypair loader preserved strictly for frozen v10.0 verification compatibility."""
    root = Path(repo_root).resolve()
    key_path = root / "build" / "tetrakrator_v10_ed25519_private.key"
    pem_path = root / "docs" / "security" / "TETRAKRATOR_V10_RELEASE_PUBLIC_KEY.pem"
    return _load_or_create_keyfile(key_path, pem_path)


def load_or_create_release_keypair(repo_root: Path = REPO_ROOT) -> Tuple[bytes, bytes, str, str]:
    """Release-only Ed25519 authority for v10.1 bundle sealing (never exposed to API/MCP/subprocesses)."""
    root = Path(repo_root).resolve()
    key_path = root / "build" / "keys" / "release" / "tetrakrator_v10_1_release_ed25519.key"
    pem_path = root / "docs" / "security" / "TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem"
    return _load_or_create_keyfile(key_path, pem_path)


def generate_ephemeral_test_keypair(label: str = "ephemeral_test") -> Tuple[bytes, bytes, str, str]:
    """In-memory disposable Ed25519 test authority (zero disk persistence)."""
    _ = label
    seed, pub = generate_keypair()
    pem_text = public_key_to_spki_pem(pub)
    key_id = hashlib.sha256(pem_text.encode("utf-8")).hexdigest()[:16]
    return seed, pub, pem_text, key_id


class RuntimeKeyringManager:
    """Manages runtime receipt signing keys separately from release keys, with rotation and revocation."""

    def __init__(
        self,
        repo_root: Path = REPO_ROOT,
        *,
        keyring_dir: Optional[Path] = None,
        trust_store_path: Optional[Path] = None,
        public_pem_path: Optional[Path] = None,
    ) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.keyring_dir = (
            Path(keyring_dir).resolve()
            if keyring_dir is not None
            else (self.repo_root / "build" / "keys" / "runtime")
        )
        self.trust_store_path = (
            Path(trust_store_path).resolve()
            if trust_store_path is not None
            else (self.repo_root / "docs" / "security" / "TETRAKRATOR_V10_1_RUNTIME_TRUST_STORE.json")
        )
        self.public_pem_path = (
            Path(public_pem_path).resolve()
            if public_pem_path is not None
            else (self.repo_root / "docs" / "security" / "TETRAKRATOR_V10_1_RUNTIME_PUBLIC_KEY.pem")
        )
        self._lock = threading.Lock()
        self.keyring_dir.mkdir(parents=True, exist_ok=True)
        self.trust_store_path.parent.mkdir(parents=True, exist_ok=True)
        self.public_pem_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_initialized()

    def _load_store_unlocked(self) -> Dict[str, Any]:
        if self.trust_store_path.is_file():
            doc = json.loads(self.trust_store_path.read_text(encoding="utf-8"))
            if isinstance(doc, dict) and isinstance(doc.get("keys"), dict):
                return doc
        return {
            "protocol": "ZKAEDI-TETRAKRATOR-SPHRAGIS-TRUST-STORE-V10-1",
            "active_key_id": "",
            "keys": {},
        }

    def _save_store_unlocked(self, store: Dict[str, Any]) -> None:
        store["updated_at_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        _atomic_write_json(self.trust_store_path, store)
        akid = store.get("active_key_id", "")
        entry = (store.get("keys") or {}).get(akid) or {}
        pem = str(entry.get("public_key_pem") or "")
        if pem:
            self.public_pem_path.write_text(pem, encoding="utf-8")

    def _create_new_active_key_unlocked(self, store: Dict[str, Any], reason: str) -> str:
        seed, pub = generate_keypair()
        pem_text = public_key_to_spki_pem(pub)
        key_id = hashlib.sha256(pem_text.encode("utf-8")).hexdigest()[:16]
        kfile = self.keyring_dir / f"runtime_{key_id}.key"
        kfile.write_text(seed.hex() + "\n", encoding="utf-8")
        _chmod_owner_only(kfile)
        now_s = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        store["keys"][key_id] = {
            "key_id": key_id,
            "role": "runtime",
            "status": "ACTIVE",
            "public_key_pem": pem_text,
            "created_at_utc": now_s,
            "reason": reason,
        }
        store["active_key_id"] = key_id
        return key_id

    def _ensure_initialized(self) -> None:
        with self._lock:
            store = self._load_store_unlocked()
            akid = str(store.get("active_key_id") or "")
            entry = (store.get("keys") or {}).get(akid)
            key_path = self.keyring_dir / f"runtime_{akid}.key" if akid else None
            if (
                not akid
                or not isinstance(entry, dict)
                or entry.get("status") != "ACTIVE"
                or key_path is None
                or not key_path.is_file()
            ):
                self._create_new_active_key_unlocked(store, reason="initial_runtime_bootstrap")
                self._save_store_unlocked(store)

    def active_signing_key(self) -> Tuple[bytes, bytes, str, str]:
        with self._lock:
            store = self._load_store_unlocked()
            akid = str(store.get("active_key_id") or "")
            entry = (store.get("keys") or {}).get(akid) or {}
            kfile = self.keyring_dir / f"runtime_{akid}.key"
            if entry.get("status") != "ACTIVE" or not kfile.is_file():
                akid = self._create_new_active_key_unlocked(store, reason="reinitialize_missing_active_key")
                self._save_store_unlocked(store)
                entry = store["keys"][akid]
                kfile = self.keyring_dir / f"runtime_{akid}.key"
            seed = bytes.fromhex(kfile.read_text(encoding="utf-8").strip())
            pub = public_key_from_seed(seed)
            pem = str(entry["public_key_pem"])
            return seed, pub, pem, akid

    def rotate_key(self, *, reason: str = "scheduled_rotation") -> Dict[str, Any]:
        with self._lock:
            store = self._load_store_unlocked()
            old_kid = str(store.get("active_key_id") or "")
            now_s = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            if old_kid and old_kid in store["keys"] and store["keys"][old_kid].get("status") == "ACTIVE":
                store["keys"][old_kid]["status"] = "ROTATED"
                store["keys"][old_kid]["rotated_at_utc"] = now_s
            new_kid = self._create_new_active_key_unlocked(store, reason=reason)
            self._save_store_unlocked(store)
            return {"previous_key_id": old_kid, "new_active_key_id": new_kid, "reason": reason}

    def revoke_key(self, key_id: str, *, reason: str = "revoked_by_policy") -> Dict[str, Any]:
        with self._lock:
            store = self._load_store_unlocked()
            entry = (store.get("keys") or {}).get(key_id)
            if not isinstance(entry, dict):
                raise KeyError(f"Unknown runtime key_id: {key_id!r}")
            now_s = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            entry["status"] = "REVOKED"
            entry["revoked_at_utc"] = now_s
            entry["revocation_reason"] = reason
            replacement_kid = None
            if store.get("active_key_id") == key_id:
                replacement_kid = self._create_new_active_key_unlocked(store, reason=f"replacement_after_revoke:{key_id}")
            self._save_store_unlocked(store)
            return {"revoked_key_id": key_id, "replacement_active_key_id": replacement_kid, "reason": reason}

    def retire_key(self, key_id: str, *, reason: str = "scheduled_retirement") -> Dict[str, Any]:
        """Transition an ACTIVE/ROTATED key to RETIRED (historical verification allowed, new auth denied)."""
        with self._lock:
            store = self._load_store_unlocked()
            entry = (store.get("keys") or {}).get(key_id)
            if not isinstance(entry, dict):
                raise KeyError(f"Unknown runtime key_id: {key_id!r}")
            now_s = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            entry["status"] = "RETIRED"
            entry["retired_at_utc"] = now_s
            entry["retirement_reason"] = reason
            replacement_kid = None
            if store.get("active_key_id") == key_id:
                replacement_kid = self._create_new_active_key_unlocked(store, reason=f"replacement_after_retire:{key_id}")
            self._save_store_unlocked(store)
            return {"retired_key_id": key_id, "replacement_active_key_id": replacement_kid, "reason": reason}

    def mark_compromised(self, key_id: str, *, reason: str = "suspected_compromise") -> Dict[str, Any]:
        """Transition a key to COMPROMISED (denied unless independently pre-compromise anchored)."""
        with self._lock:
            store = self._load_store_unlocked()
            entry = (store.get("keys") or {}).get(key_id)
            if not isinstance(entry, dict):
                raise KeyError(f"Unknown runtime key_id: {key_id!r}")
            now_s = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            entry["status"] = "COMPROMISED"
            entry["compromised_at_utc"] = now_s
            entry["compromise_reason"] = reason
            replacement_kid = None
            if store.get("active_key_id") == key_id:
                replacement_kid = self._create_new_active_key_unlocked(store, reason=f"replacement_after_compromise:{key_id}")
            self._save_store_unlocked(store)
            return {"compromised_key_id": key_id, "replacement_active_key_id": replacement_kid, "reason": reason}

    def export_public_trust_store(self) -> Dict[str, Any]:
        with self._lock:
            return json.loads(json.dumps(self._load_store_unlocked()))

    def verify_role_separation(self, release_public_key_pem: str) -> Dict[str, Any]:
        rel_kid = hashlib.sha256(release_public_key_pem.encode("utf-8")).hexdigest()[:16]
        store = self.export_public_trust_store()
        overlap = [kid for kid in (store.get("keys") or {}) if kid == rel_kid]
        if overlap:
            raise RuntimeError(f"Key separation violation: runtime keyring shares release key_id {rel_kid}")
        return {
            "separated": True,
            "release_key_id": rel_kid,
            "runtime_active_key_id": store.get("active_key_id"),
            "runtime_key_count": len(store.get("keys") or {}),
        }


def load_or_create_runtime_keypair(repo_root: Path = REPO_ROOT) -> Tuple[bytes, bytes, str, str]:
    """Convenience accessor for active v10.1 runtime receipt key (separated from release authority)."""
    return RuntimeKeyringManager(repo_root).active_signing_key()


def _is_hex_string(val: Any, length: int) -> bool:
    if not isinstance(val, str) or len(val) != length:
        return False
    try:
        bytes.fromhex(val)
        return True
    except ValueError:
        return False


def _is_num_or_none(val: Any) -> bool:
    if val is None:
        return True
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return False
    return math.isfinite(float(val))


def parse_utc_timestamp(ts_str: Any) -> float:
    if not isinstance(ts_str, str) or not ts_str.strip():
        raise ValueError("empty timestamp_utc")
    txt = ts_str.strip()
    if txt.endswith("Z"):
        txt = txt[:-1] + "+00:00"
    dt = datetime.fromisoformat(txt)
    if dt.tzinfo is None:
        raise ValueError("timestamp_utc missing timezone")
    return dt.timestamp()


def validate_receipt_schema(receipt: Dict[str, Any], *, strict_v1_1: bool = False) -> Tuple[bool, str]:
    if not isinstance(receipt, dict):
        return False, "receipt must be a JSON object"
    for key in REQUIRED_TOP_KEYS:
        if key not in receipt:
            return False, f"missing required field: {key}"
    ver = receipt.get("schema_version")
    if ver not in ALLOWED_SCHEMA_VERSIONS:
        return False, f"unsupported schema_version: {ver!r}"
    if strict_v1_1 and ver != RECEIPT_SCHEMA_VERSION_V1_1:
        return False, f"expected schema_version {RECEIPT_SCHEMA_VERSION_V1_1}, got {ver!r}"

    rid = receipt.get("receipt_id")
    nonce = receipt.get("request_nonce")
    if not isinstance(rid, str) or not rid.strip() or not isinstance(nonce, str) or not nonce.strip():
        return False, "empty receipt_id or request_nonce"

    try:
        parse_utc_timestamp(receipt.get("timestamp_utc"))
    except (ValueError, TypeError) as exc:
        return False, f"invalid timestamp_utc: {exc}"

    exec_status = receipt.get("execution_status")
    if exec_status not in ALLOWED_EXECUTION_STATUSES:
        return False, f"invalid execution_status: {exec_status!r}"

    prov = receipt.get("provenance")
    exe = receipt.get("execution")
    num = receipt.get("numerical_contract")
    eco = receipt.get("economics")
    gov = receipt.get("governance")
    sig_obj = receipt.get("signature")
    if not all(isinstance(x, dict) for x in (prov, exe, num, eco, gov, sig_obj)):
        return False, "provenance/execution/numerical_contract/economics/governance/signature must be objects"

    for fld in ("source_sha256", "snapshot_sha256", "model_sha256", "kernel_sha256"):
        if fld not in prov or not isinstance(prov[fld], str):
            return False, f"missing provenance.{fld}"
        if (ver == RECEIPT_SCHEMA_VERSION_V1_1 or strict_v1_1) and fld in ("source_sha256", "snapshot_sha256"):
            if not _is_hex_string(prov[fld], 64):
                return False, f"v1.1 requires 64-hex provenance.{fld}"

    for fld in ("requested_backend", "actual_backend", "hardware_target", "dtype", "input_sha256", "output_sha256"):
        if fld not in exe or not isinstance(exe[fld], str) or not exe[fld].strip():
            return False, f"invalid execution.{fld}"
    if not _is_hex_string(exe["input_sha256"], 64) or not _is_hex_string(exe["output_sha256"], 64):
        return False, "execution.input_sha256 and output_sha256 must be 64-hex SHA-256 digests"
    if not isinstance(exe.get("active_providers"), list) or not isinstance(exe.get("fallback_detected"), bool):
        return False, "execution.active_providers must be list and fallback_detected must be bool"

    if "reference_backend" not in num or not isinstance(num["reference_backend"], str):
        return False, "missing numerical_contract.reference_backend"
    for nf in ("max_abs_diff", "max_rel_diff", "max_ulp_diff"):
        if nf in num and not _is_num_or_none(num[nf]):
            return False, f"invalid non-finite or bool numerical_contract.{nf}"
    tol_pass = num.get("tolerance_passed")
    if tol_pass is not None and not isinstance(tol_pass, bool):
        return False, "numerical_contract.tolerance_passed must be bool or null"
    if exec_status in VERIFIED_EXECUTION_STATUSES and tol_pass is False:
        return False, "semantic violation: VERIFIED execution_status with tolerance_passed=False"

    for ef in ("queue_ms", "transfer_ms", "kernel_ms", "verification_ms", "total_ms", "energy_joules"):
        if ef in eco and not _is_num_or_none(eco[ef]):
            return False, f"invalid economics.{ef}"

    if not isinstance(gov.get("attestation_level"), str) or not gov["attestation_level"].strip():
        return False, "missing governance.attestation_level"
    if sig_obj.get("algorithm") != "Ed25519":
        return False, f"unsupported signature algorithm: {sig_obj.get('algorithm')!r}"
    if not _is_hex_string(sig_obj.get("key_id"), 16):
        return False, "signature.key_id must be 16-hex SHA-256 prefix"
    if not _is_hex_string(sig_obj.get("value"), 128):
        return False, "signature value must be 128-char Ed25519 hex"
    issuer_role = sig_obj.get("issuer_role")
    if issuer_role is not None:
        if issuer_role not in ALLOWED_SIGNING_ROLES:
            return False, f"unknown issuer_role: {issuer_role!r}"
        if issuer_role == "release":
            return False, "release authority is prohibited from signing compute receipts"

    return True, "ok"


class ReceiptReplayGuard:
    """Thread-safe in-memory bounded LRU replay detector over (receipt_id, request_nonce)."""

    def __init__(self, max_entries: int = 100_000) -> None:
        if isinstance(max_entries, bool) or not isinstance(max_entries, int) or max_entries <= 0:
            raise ValueError(f"max_entries must be a positive int, got {max_entries!r}")
        self.max_entries = max_entries
        self._lock = threading.Lock()
        self._seen: "OrderedDict[Tuple[str, str], float]" = OrderedDict()

    def check_and_record(self, receipt_id: str, request_nonce: str) -> bool:
        key = (str(receipt_id), str(request_nonce))
        with self._lock:
            if key in self._seen:
                return False
            while len(self._seen) >= self.max_entries:
                self._seen.popitem(last=False)
            self._seen[key] = time.time()
            return True

    def clear(self) -> None:
        with self._lock:
            self._seen.clear()


class DurableReceiptConsumer:
    """MNEMOSYNE I: Cross-process persistent SQLite WAL replay & freshness consumption guard."""

    def __init__(
        self,
        db_path: Path,
        *,
        max_age_s: float = 300.0,
        max_future_skew_s: float = 60.0,
    ) -> None:
        if isinstance(max_age_s, bool) or not isinstance(max_age_s, (int, float)) or float(max_age_s) <= 0.0:
            raise ValueError(f"max_age_s must be positive, got {max_age_s!r}")
        self.db_path = Path(db_path).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.max_age_s = float(max_age_s)
        self.max_future_skew_s = float(max_future_skew_s)
        self._thread_lock = threading.Lock()
        self._wait_ev = threading.Event()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, isolation_level=None)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=FULL;")
        conn.execute("PRAGMA busy_timeout=15000;")
        return conn

    def _init_schema(self) -> None:
        with self._thread_lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS consumed_receipts (
                        issuer_key_id TEXT NOT NULL,
                        request_nonce TEXT NOT NULL,
                        receipt_id TEXT NOT NULL UNIQUE,
                        receipt_ts_s REAL NOT NULL,
                        consumed_at_s REAL NOT NULL,
                        expires_at_s REAL NOT NULL,
                        PRIMARY KEY (issuer_key_id, request_nonce)
                    );
                    """
                )
                conn.execute("CREATE INDEX IF NOT EXISTS idx_consumed_expires ON consumed_receipts(expires_at_s);")
            finally:
                conn.close()

    def consume(
        self,
        receipt: Dict[str, Any],
        public_key_pem: Optional[str] = None,
        *,
        trust_store: Optional[Dict[str, Any]] = None,
        allowed_roles: Iterable[str] = ("runtime", "ephemeral_test"),
        now_s: Optional[float] = None,
        strict_v1_1: bool = False,
    ) -> Dict[str, Any]:
        """Verify cryptographically & freshness-wise, then atomically record (issuer_key_id, request_nonce) in SQLite WAL."""
        eff_now = float(now_s) if now_s is not None else time.time()
        vres = verify_compute_receipt(
            receipt,
            public_key_pem,
            trust_store=trust_store,
            allowed_roles=allowed_roles,
            max_age_s=self.max_age_s,
            max_future_skew_s=self.max_future_skew_s,
            now_s=eff_now,
            strict_v1_1=strict_v1_1,
            replay_guard=None,
        )
        if not vres.get("valid"):
            return {"consumed": False, "valid": False, "reason": vres.get("reason", "invalid_receipt")}

        key_id = str(vres["key_id"])
        rid = str(receipt["receipt_id"])
        nonce = str(receipt["request_nonce"])
        rcpt_ts = parse_utc_timestamp(receipt["timestamp_utc"])
        exp_ts = eff_now + self.max_age_s

        with self._thread_lock:
            conn = self._connect()
            try:
                deadline = time.perf_counter() + 20.0
                while True:
                    try:
                        conn.execute("BEGIN IMMEDIATE;")
                        conn.execute(
                            """
                            INSERT INTO consumed_receipts
                            (issuer_key_id, request_nonce, receipt_id, receipt_ts_s, consumed_at_s, expires_at_s)
                            VALUES (?, ?, ?, ?, ?, ?);
                            """,
                            (key_id, nonce, rid, rcpt_ts, eff_now, exp_ts),
                        )
                        conn.execute("COMMIT;")
                        return {
                            "consumed": True,
                            "valid": True,
                            "reason": "consumed_durable_wal",
                            "receipt_id": rid,
                            "key_id": key_id,
                        }
                    except sqlite3.IntegrityError:
                        try:
                            conn.execute("ROLLBACK;")
                        except sqlite3.OperationalError as rb_exc:
                            sys.stderr.write(f"wal rollback notice: {rb_exc}\n")
                        return {
                            "consumed": False,
                            "valid": False,
                            "reason": "replay_detected_durable_wal",
                            "receipt_id": rid,
                            "key_id": key_id,
                        }
                    except sqlite3.OperationalError as op_exc:
                        try:
                            conn.execute("ROLLBACK;")
                        except sqlite3.OperationalError as rb_exc:
                            sys.stderr.write(f"wal op rollback notice: {rb_exc}\n")
                        if time.perf_counter() >= deadline:
                            return {"consumed": False, "valid": False, "reason": f"wal_lock_timeout:{op_exc}"}
                        self._wait_ev.wait(0.002)
            finally:
                conn.close()

    def prune_expired(self, *, now_s: Optional[float] = None) -> int:
        eff_now = float(now_s) if now_s is not None else time.time()
        with self._thread_lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                cur = conn.execute("DELETE FROM consumed_receipts WHERE expires_at_s < ?;", (eff_now,))
                conn.execute("COMMIT;")
                return int(cur.rowcount)
            finally:
                conn.close()

    def count(self) -> int:
        conn = self._connect()
        try:
            row = conn.execute("SELECT COUNT(*) FROM consumed_receipts;").fetchone()
            return int(row[0]) if row else 0
        finally:
            conn.close()


_TRUST_EPOCH_PREFIX = b"ZKAEDI-ANEXARTESIA-TRUST-STORE-V1\n"
_MERKLE_BATCH_PREFIX = b"ZKAEDI-ANEXARTESIA-MERKLE-V1\n"
_IRREVERSIBLE_KEY_RANK: Dict[str, int] = {
    "ACTIVE": 0,
    "ROTATED": 1,
    "RETIRED": 1,
    "REVOKED": 2,
    "COMPROMISED": 3,
}


def build_signed_trust_store_epoch(
    *,
    epoch: int,
    prev_trust_store_sha256: str,
    keys: Dict[str, Dict[str, Any]],
    active_key_id: str,
    signer_seed32: bytes,
    signer_key_id: str,
    timestamp_utc: Optional[str] = None,
) -> Dict[str, Any]:
    """CHRONOS: Construct a signed monotonic trust-store epoch with explicit 5-state key metadata."""
    if isinstance(epoch, bool) or not isinstance(epoch, int) or epoch <= 0:
        raise ValueError(f"epoch must be positive int, got {epoch!r}")
    body: Dict[str, Any] = {
        "protocol": "ZKAEDI-ANEXARTESIA-TRUST-STORE-EPOCH-V1",
        "epoch": epoch,
        "prev_trust_store_sha256": str(prev_trust_store_sha256),
        "timestamp_utc": timestamp_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "active_key_id": active_key_id,
        "keys": keys,
    }
    canon = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    epoch_sha = hashlib.sha256(canon).hexdigest()
    sig64 = sign_ed25519(signer_seed32, _TRUST_EPOCH_PREFIX + canon)
    body["epoch_sha256"] = epoch_sha
    body["signature"] = {"algorithm": "Ed25519", "key_id": signer_key_id, "value": sig64.hex()}
    return body


def verify_signed_trust_store_epoch(epoch_doc: Dict[str, Any], root_public_key_pem: str) -> Tuple[bool, str, str]:
    if not isinstance(epoch_doc, dict):
        return False, "epoch must be dict", ""
    ep = epoch_doc.get("epoch")
    if isinstance(ep, bool) or not isinstance(ep, int) or ep <= 0:
        return False, "invalid epoch number", ""
    sig_obj = epoch_doc.get("signature")
    if not isinstance(sig_obj, dict) or sig_obj.get("algorithm") != "Ed25519":
        return False, "invalid trust store signature object", ""
    exp_kid = hashlib.sha256(root_public_key_pem.encode("utf-8")).hexdigest()[:16]
    if sig_obj.get("key_id") != exp_kid:
        return False, f"trust store signer key_id mismatch: {sig_obj.get('key_id')!r}", ""
    payload = {k: v for k, v in epoch_doc.items() if k not in ("signature", "epoch_sha256")}
    canon = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    calc_sha = hashlib.sha256(canon).hexdigest()
    if epoch_doc.get("epoch_sha256") != calc_sha:
        return False, "epoch_sha256 mismatch", ""
    try:
        pub32 = spki_pem_to_public_key(root_public_key_pem)
        sig64 = bytes.fromhex(str(sig_obj.get("value") or ""))
    except (ValueError, TypeError) as exc:
        return False, f"malformed trust store signature: {exc}", ""
    if not verify_ed25519(pub32, _TRUST_EPOCH_PREFIX + canon, sig64):
        return False, "trust store Ed25519 signature invalid", ""
    return True, "verified", calc_sha


class TrustStoreRollbackGuard:
    """CHRONOS: SQLite WAL monotonic epoch + hash-chain + irreversible key-state enforcement."""

    def __init__(self, db_path: Path, root_public_key_pem: str) -> None:
        self.db_path = Path(db_path).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.root_public_key_pem = root_public_key_pem
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, isolation_level=None)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=FULL;")
        return conn

    def _init_db(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS trust_epochs (
                        epoch INTEGER PRIMARY KEY,
                        epoch_sha256 TEXT NOT NULL,
                        prev_sha256 TEXT NOT NULL,
                        keys_json TEXT NOT NULL,
                        applied_at_s REAL NOT NULL
                    );
                    """
                )
            finally:
                conn.close()

    def apply_epoch(self, epoch_doc: Dict[str, Any]) -> Dict[str, Any]:
        sig_ok, reason, calc_sha = verify_signed_trust_store_epoch(epoch_doc, self.root_public_key_pem)
        if not sig_ok:
            return {"accepted": False, "reason": reason}

        ep = int(epoch_doc["epoch"])
        prev_sha = str(epoch_doc.get("prev_trust_store_sha256") or "")
        new_keys: Dict[str, Any] = dict(epoch_doc.get("keys") or {})

        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                row = conn.execute(
                    "SELECT epoch, epoch_sha256, keys_json FROM trust_epochs ORDER BY epoch DESC LIMIT 1;"
                ).fetchone()
                if row is not None:
                    cur_epoch, cur_sha, cur_keys_json = int(row[0]), str(row[1]), str(row[2])
                    if ep < cur_epoch:
                        conn.execute("ROLLBACK;")
                        return {"accepted": False, "reason": f"rollback_rejected:epoch_{ep}_lt_{cur_epoch}"}
                    if ep == cur_epoch:
                        conn.execute("ROLLBACK;")
                        return {"accepted": False, "reason": f"duplicate_or_equivocated_epoch_{ep}"}
                    if prev_sha != cur_sha:
                        conn.execute("ROLLBACK;")
                        return {"accepted": False, "reason": "hash_chain_broken_prev_sha256_mismatch"}
                    old_keys = json.loads(cur_keys_json)
                    for kid, old_entry in old_keys.items():
                        old_rank = _IRREVERSIBLE_KEY_RANK.get(str(old_entry.get("status") or ""), 99)
                        if kid not in new_keys and old_rank >= 2:
                            conn.execute("ROLLBACK;")
                            return {"accepted": False, "reason": f"revoked_or_compromised_key_erased:{kid}"}
                        if kid in new_keys:
                            new_st = str(new_keys[kid].get("status") or "UNKNOWN")
                            new_rank = _IRREVERSIBLE_KEY_RANK.get(new_st, -1)
                            if new_rank < old_rank:
                                conn.execute("ROLLBACK;")
                                return {"accepted": False, "reason": f"key_state_downgrade_rejected:{kid}:{old_entry.get('status')}->{new_st}"}
                else:
                    if prev_sha not in ("", "0" * 64):
                        conn.execute("ROLLBACK;")
                        return {"accepted": False, "reason": "genesis_epoch_must_anchor_zero_prev"}

                conn.execute(
                    "INSERT INTO trust_epochs (epoch, epoch_sha256, prev_sha256, keys_json, applied_at_s) VALUES (?, ?, ?, ?, ?);",
                    (ep, calc_sha, prev_sha, json.dumps(new_keys, sort_keys=True), time.time()),
                )
                conn.execute("COMMIT;")
                return {"accepted": True, "reason": "epoch_committed", "epoch": ep, "epoch_sha256": calc_sha}
            finally:
                conn.close()

    def current_state(self) -> Dict[str, Any]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT epoch, epoch_sha256, keys_json FROM trust_epochs ORDER BY epoch DESC LIMIT 1;"
            ).fetchone()
            if row is None:
                return {"epoch": 0, "epoch_sha256": "0" * 64, "keys": {}}
            return {"epoch": int(row[0]), "epoch_sha256": str(row[1]), "keys": json.loads(str(row[2]))}
        finally:
            conn.close()


class TransactionalEffectJournal:
    """MNEMOSYNE II: Atomic SQLite WAL receipt consumption + crash-consistent idempotent side-effect outbox."""

    def __init__(self, db_path: Path, *, max_age_s: float = 300.0, max_future_skew_s: float = 60.0) -> None:
        self.db_path = Path(db_path).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.max_age_s = float(max_age_s)
        self.max_future_skew_s = float(max_future_skew_s)
        self._lock = threading.Lock()
        self._wait_ev = threading.Event()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, isolation_level=None)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=FULL;")
        conn.execute("PRAGMA busy_timeout=15000;")
        return conn

    def _init_schema(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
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
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS effect_outbox (
                        receipt_id TEXT PRIMARY KEY,
                        effect_key TEXT NOT NULL UNIQUE,
                        state TEXT NOT NULL CHECK(state IN ('PREPARED', 'COMMITTED')),
                        payload_sha256 TEXT NOT NULL,
                        commit_count INTEGER NOT NULL DEFAULT 0
                    );
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS committed_effects (
                        effect_key TEXT PRIMARY KEY,
                        receipt_id TEXT NOT NULL UNIQUE,
                        committed_at_s REAL NOT NULL
                    );
                    """
                )
            finally:
                conn.close()

    def prepare_and_consume(
        self,
        receipt: Dict[str, Any],
        effect_key: str,
        effect_payload: Any,
        public_key_pem: Optional[str] = None,
        *,
        trust_store: Optional[Dict[str, Any]] = None,
        allowed_roles: Iterable[str] = RUNTIME_ALLOWED_ROLES,
        now_s: Optional[float] = None,
    ) -> Dict[str, Any]:
        eff_now = float(now_s) if now_s is not None else time.time()
        vres = verify_compute_receipt(
            receipt,
            public_key_pem,
            trust_store=trust_store,
            allowed_roles=allowed_roles,
            max_age_s=self.max_age_s,
            max_future_skew_s=self.max_future_skew_s,
            now_s=eff_now,
        )
        if not vres.get("valid"):
            return {"prepared": False, "reason": vres.get("reason", "invalid_receipt")}

        rid = str(receipt["receipt_id"])
        nonce = str(receipt["request_nonce"])
        kid = str(vres["key_id"])
        rcpt_ts = parse_utc_timestamp(receipt["timestamp_utc"])
        payload_sha = sha256_canonical_json(effect_payload)

        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                try:
                    conn.execute(
                        "INSERT INTO consumed_receipts (issuer_key_id, request_nonce, receipt_id, receipt_ts_s, consumed_at_s) VALUES (?, ?, ?, ?, ?);",
                        (kid, nonce, rid, rcpt_ts, eff_now),
                    )
                    conn.execute(
                        "INSERT INTO effect_outbox (receipt_id, effect_key, state, payload_sha256, commit_count) VALUES (?, ?, 'PREPARED', ?, 0);",
                        (rid, effect_key, payload_sha),
                    )
                    conn.execute("COMMIT;")
                    return {"prepared": True, "receipt_id": rid, "effect_key": effect_key}
                except sqlite3.IntegrityError:
                    conn.execute("ROLLBACK;")
                    return {"prepared": False, "reason": "replay_or_duplicate_effect"}
            finally:
                conn.close()

    def commit_prepared_effect(self, receipt_id: str) -> Dict[str, Any]:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                row = conn.execute(
                    "SELECT effect_key, state, commit_count FROM effect_outbox WHERE receipt_id = ?;",
                    (receipt_id,),
                ).fetchone()
                if row is None:
                    conn.execute("ROLLBACK;")
                    return {"committed": False, "newly_applied": False, "reason": "unknown_receipt_id"}
                ek, state, _cnt = str(row[0]), str(row[1]), int(row[2])
                if state == "COMMITTED":
                    conn.execute("COMMIT;")
                    return {"committed": True, "newly_applied": False, "effect_key": ek}
                conn.execute(
                    "INSERT INTO committed_effects (effect_key, receipt_id, committed_at_s) VALUES (?, ?, ?);",
                    (ek, receipt_id, time.time()),
                )
                conn.execute(
                    "UPDATE effect_outbox SET state = 'COMMITTED', commit_count = commit_count + 1 WHERE receipt_id = ?;",
                    (receipt_id,),
                )
                conn.execute("COMMIT;")
                return {"committed": True, "newly_applied": True, "effect_key": ek}
            finally:
                conn.close()

    def recover_prepared_effects(self) -> List[Dict[str, Any]]:
        conn = self._connect()
        try:
            rids = [str(r[0]) for r in conn.execute("SELECT receipt_id FROM effect_outbox WHERE state = 'PREPARED';").fetchall()]
        finally:
            conn.close()
        return [self.commit_prepared_effect(rid) for rid in rids]

    def summary(self) -> Dict[str, int]:
        conn = self._connect()
        try:
            cons = int(conn.execute("SELECT COUNT(*) FROM consumed_receipts;").fetchone()[0])
            effs = int(conn.execute("SELECT COUNT(*) FROM committed_effects;").fetchone()[0])
            prep = int(conn.execute("SELECT COUNT(*) FROM effect_outbox WHERE state = 'PREPARED';").fetchone()[0])
            dup = int(conn.execute("SELECT COUNT(*) FROM effect_outbox WHERE commit_count > 1;").fetchone()[0])
            return {"consumed_receipts": cons, "committed_effects": effs, "pending_prepared": prep, "duplicate_commits": dup}
        finally:
            conn.close()


def _merkle_leaf_hash(receipt: Dict[str, Any]) -> bytes:
    canon = json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(b"\x00" + canon).digest()


def build_merkle_receipt_batch(receipts: Sequence[Dict[str, Any]], seed32: bytes, key_id: str) -> Dict[str, Any]:
    """Build a binary SHA-256 Merkle tree over receipts and sign the root with one Ed25519 signature."""
    if not receipts:
        raise ValueError("build_merkle_receipt_batch requires at least 1 receipt")
    level = [_merkle_leaf_hash(r) for r in receipts]
    levels: List[List[bytes]] = [list(level)]
    while len(level) > 1:
        nxt: List[bytes] = []
        for i in range(0, len(level), 2):
            left = level[i]
            right = level[i + 1] if (i + 1) < len(level) else left
            nxt.append(hashlib.sha256(b"\x01" + left + right).digest())
        level = nxt
        levels.append(list(level))

    root = level[0]
    sig64 = sign_ed25519(seed32, _MERKLE_BATCH_PREFIX + root)
    proofs: List[List[Dict[str, str]]] = []
    for idx in range(len(receipts)):
        cur_idx = idx
        p_items: List[Dict[str, str]] = []
        for lvl in levels[:-1]:
            if cur_idx % 2 == 0:
                sib = lvl[cur_idx + 1] if (cur_idx + 1) < len(lvl) else lvl[cur_idx]
                p_items.append({"pos": "right", "hash": sib.hex()})
            else:
                sib = lvl[cur_idx - 1]
                p_items.append({"pos": "left", "hash": sib.hex()})
            cur_idx //= 2
        proofs.append(p_items)

    return {
        "protocol": "ZKAEDI-ANEXARTESIA-MERKLE-BATCH-V1",
        "batch_size": len(receipts),
        "merkle_root": root.hex(),
        "key_id": key_id,
        "signature": sig64.hex(),
        "proofs": proofs,
    }


def verify_merkle_inclusion_proof(
    receipt: Dict[str, Any],
    proof: Sequence[Dict[str, str]],
    root_hex: str,
    signature_hex: str,
    public_key_pem: str,
) -> bool:
    """Verify both the Ed25519 batch root signature and individual Merkle inclusion proof."""
    try:
        root_b = bytes.fromhex(root_hex)
        sig64 = bytes.fromhex(signature_hex)
        pub32 = spki_pem_to_public_key(public_key_pem)
    except (ValueError, TypeError):
        return False
    if len(root_b) != 32 or not verify_ed25519(pub32, _MERKLE_BATCH_PREFIX + root_b, sig64):
        return False
    cur = _merkle_leaf_hash(receipt)
    for step in proof:
        try:
            sib = bytes.fromhex(str(step.get("hash") or ""))
        except ValueError:
            return False
        if len(sib) != 32:
            return False
        if step.get("pos") == "right":
            cur = hashlib.sha256(b"\x01" + cur + sib).digest()
        elif step.get("pos") == "left":
            cur = hashlib.sha256(b"\x01" + sib + cur).digest()
        else:
            return False
    return cur == root_b


def build_signed_compute_receipt(
    *,
    seed32: bytes,
    key_id: str,
    requested_backend: str,
    actual_backend: str,
    hardware_target: str,
    active_providers: List[str],
    fallback_detected: bool,
    dtype: str,
    input_sha256: str,
    output_sha256: str,
    source_sha256: str = "",
    snapshot_sha256: str = "",
    model_sha256: str = "",
    kernel_sha256: str = "",
    reference_backend: str = "python_fp64",
    max_abs_diff: Optional[float] = None,
    max_rel_diff: Optional[float] = None,
    max_ulp_diff: Optional[int] = None,
    tolerance_passed: Optional[bool] = None,
    queue_ms: Optional[float] = None,
    transfer_ms: Optional[float] = None,
    kernel_ms: Optional[float] = None,
    verification_ms: Optional[float] = None,
    total_ms: Optional[float] = None,
    energy_joules: Optional[float] = None,
    cache_hit: bool = False,
    policy_sha256: str = "",
    resource_budget_passed: Optional[bool] = True,
    hardware_contention: str = "UNKNOWN",
    execution_status: str = "VERIFIED",
    receipt_id: Optional[str] = None,
    request_nonce: Optional[str] = None,
    timestamp_utc: Optional[str] = None,
    schema_version: str = RECEIPT_SCHEMA_VERSION,
    issuer_role: str = "runtime",
    op_name: str = "",
    operator_placement_evidence: Optional[Dict[str, Any]] = None,
    hardware_attribution_level: str = ATTESTATION_NOTICE,
) -> Dict[str, Any]:
    if issuer_role == "release":
        raise ValueError("SPHRAGIS violation: release authority cannot sign runtime compute receipts")
    if issuer_role not in ALLOWED_SIGNING_ROLES:
        raise ValueError(f"Unsupported issuer_role: {issuer_role!r}")
    if execution_status not in ALLOWED_EXECUTION_STATUSES:
        raise ValueError(f"Unsupported execution_status: {execution_status!r}")
    if execution_status in VERIFIED_EXECUTION_STATUSES and tolerance_passed is False:
        raise ValueError("ORTHOTES violation: refusing to sign VERIFIED receipt when tolerance_passed=False")

    rid = receipt_id or f"rcpt_{secrets.token_hex(12)}"
    nonce = request_nonce or secrets.token_hex(16)
    ts = timestamp_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    exec_block: Dict[str, Any] = {
        "requested_backend": requested_backend,
        "actual_backend": actual_backend,
        "hardware_target": hardware_target,
        "active_providers": list(active_providers),
        "fallback_detected": bool(fallback_detected),
        "dtype": dtype,
        "input_sha256": input_sha256,
        "output_sha256": output_sha256,
    }
    if op_name:
        exec_block["op_name"] = op_name
    if operator_placement_evidence is not None:
        exec_block["operator_placement_evidence"] = operator_placement_evidence

    body: Dict[str, Any] = {
        "schema_version": schema_version,
        "receipt_id": rid,
        "request_nonce": nonce,
        "timestamp_utc": ts,
        "execution_status": execution_status,
        "provenance": {
            "source_sha256": source_sha256,
            "snapshot_sha256": snapshot_sha256,
            "model_sha256": model_sha256,
            "kernel_sha256": kernel_sha256,
        },
        "execution": exec_block,
        "numerical_contract": {
            "reference_backend": reference_backend,
            "max_abs_diff": max_abs_diff,
            "max_rel_diff": max_rel_diff,
            "max_ulp_diff": max_ulp_diff,
            "tolerance_passed": tolerance_passed,
        },
        "economics": {
            "queue_ms": queue_ms,
            "transfer_ms": transfer_ms,
            "kernel_ms": kernel_ms,
            "verification_ms": verification_ms,
            "total_ms": total_ms,
            "energy_joules": energy_joules,
            "cache_hit": bool(cache_hit),
        },
        "governance": {
            "policy_sha256": policy_sha256,
            "resource_budget_passed": resource_budget_passed,
            "hardware_contention": hardware_contention,
            "attestation_level": hardware_attribution_level,
        },
    }
    sig_meta: Dict[str, Any] = {
        "algorithm": "Ed25519",
        "key_id": key_id,
    }
    if schema_version == RECEIPT_SCHEMA_VERSION_V1_1:
        sig_meta["issuer_role"] = issuer_role
    # Note: signature.value covers canonical JSON of all fields except "signature".
    msg = canonical_receipt_signing_bytes(body)
    sig64 = sign_ed25519(seed32, msg)
    sig_meta["value"] = sig64.hex()
    body["signature"] = sig_meta
    return body


def verify_compute_receipt(
    receipt: Dict[str, Any],
    public_key_pem: Optional[str] = None,
    *,
    trust_store: Optional[Dict[str, Any]] = None,
    replay_guard: Optional[ReceiptReplayGuard] = None,
    expected_key_id: Optional[str] = None,
    allowed_roles: Iterable[str] = RUNTIME_ALLOWED_ROLES,
    max_age_s: Optional[float] = None,
    max_future_skew_s: float = 60.0,
    now_s: Optional[float] = None,
    strict_v1_1: bool = False,
    verification_purpose: str = "historical_verification",
    independent_anchor_digests: Optional[Iterable[str]] = None,
    allow_historical_revoked: bool = False,
) -> Dict[str, Any]:
    """Stateless, idempotent cryptographic & schema verification using public key / public trust store ONLY."""
    schema_ok, schema_reason = validate_receipt_schema(receipt, strict_v1_1=strict_v1_1)
    if not schema_ok:
        return {"valid": False, "reason": schema_reason}

    rid = str(receipt["receipt_id"])
    nonce = str(receipt["request_nonce"])
    sig_obj = receipt["signature"]
    sig_kid = str(sig_obj["key_id"])
    sig_hex = str(sig_obj["value"])

    if expected_key_id is not None and sig_kid != expected_key_id:
        return {"valid": False, "reason": f"unexpected key_id: {sig_kid!r}"}

    resolved_pem = public_key_pem
    resolved_role = sig_obj.get("issuer_role")
    if trust_store is not None:
        entry = (trust_store.get("keys") or {}).get(sig_kid)
        if not isinstance(entry, dict):
            return {"valid": False, "reason": f"unknown trust_store key_id: {sig_kid!r}"}
        key_status = str(entry.get("status") or "UNKNOWN")
        anchors = set(independent_anchor_digests) if independent_anchor_digests is not None else set()
        rcpt_digest = sha256_canonical_json(receipt)

        if verification_purpose == "new_authorization":
            if key_status != "ACTIVE":
                return {"valid": False, "reason": f"key not active for new_authorization (status={key_status})"}
        else:
            if key_status in ("ACTIVE", "ROTATED", "RETIRED"):
                pass
            elif key_status == "COMPROMISED":
                if not anchors or rcpt_digest not in anchors:
                    return {"valid": False, "reason": f"compromised key requires independent pre-compromise anchor: {sig_kid}"}
            elif key_status == "REVOKED":
                if not (allow_historical_revoked and anchors and rcpt_digest in anchors):
                    return {"valid": False, "reason": f"signing key revoked: {sig_kid}"}
            else:
                return {"valid": False, "reason": f"untrusted key status: {key_status!r}"}

        role = str(entry.get("role") or "")
        if role not in set(allowed_roles):
            return {"valid": False, "reason": f"disallowed key role: {role!r}"}
        resolved_role = role
        store_pem = str(entry.get("public_key_pem") or "")
        if resolved_pem is not None and resolved_pem != store_pem:
            return {"valid": False, "reason": "public_key_pem disagrees with trust_store entry"}
        resolved_pem = store_pem

    if resolved_role is not None and str(resolved_role) not in set(allowed_roles):
        return {"valid": False, "reason": f"disallowed signature issuer_role: {resolved_role!r}"}

    if not isinstance(resolved_pem, str) or not resolved_pem.strip():
        return {"valid": False, "reason": "no public_key_pem or trust_store entry available"}

    pem_key_id = hashlib.sha256(resolved_pem.encode("utf-8")).hexdigest()[:16]
    if sig_kid != pem_key_id:
        return {"valid": False, "reason": f"key_id mismatch: {sig_kid!r} != {pem_key_id!r}"}

    if max_age_s is not None:
        eff_now = float(now_s) if now_s is not None else time.time()
        rcpt_ts = parse_utc_timestamp(receipt["timestamp_utc"])
        age = eff_now - rcpt_ts
        if age > float(max_age_s):
            return {"valid": False, "reason": f"receipt expired (age={age:.2f}s > max_age_s={max_age_s})"}
        if rcpt_ts - eff_now > float(max_future_skew_s):
            return {"valid": False, "reason": "receipt timestamp too far in future"}

    try:
        pub32 = spki_pem_to_public_key(resolved_pem)
        sig64 = bytes.fromhex(sig_hex)
        msg = canonical_receipt_signing_bytes(receipt)
    except (ValueError, TypeError) as exc:
        return {"valid": False, "reason": f"malformed encoding: {exc}"}

    if not verify_ed25519(pub32, msg, sig64):
        return {"valid": False, "reason": "ed25519 signature verification failed"}

    if replay_guard is not None:
        if not replay_guard.check_and_record(rid, nonce):
            return {"valid": False, "reason": "replay detected (duplicate receipt_id/request_nonce)"}

    return {"valid": True, "reason": "verified", "receipt_id": rid, "key_id": pem_key_id}


def _champ_worker(args: Tuple[int, int, str, str, str]) -> Tuple[int, int]:
    start_idx, count, seed_hex, pem_text, key_id = args
    seed32 = bytes.fromhex(seed_hex)
    valid_ok = 0
    tampered_rej = 0

    for offset in range(count):
        idx = start_idx + offset
        rcpt = build_signed_compute_receipt(
            seed32=seed32,
            key_id=key_id,
            requested_backend="radeon_dml1",
            actual_backend="radeon_dml1",
            hardware_target="AMD Radeon DirectML Device 1",
            active_providers=["DmlExecutionProvider", "CPUExecutionProvider"],
            fallback_detected=False,
            dtype="float32",
            input_sha256=hashlib.sha256(f"in:{idx}".encode("ascii")).hexdigest(),
            output_sha256=hashlib.sha256(f"out:{idx}".encode("ascii")).hexdigest(),
            source_sha256="a" * 64,
            snapshot_sha256="b" * 64,
            model_sha256="c" * 64,
            kernel_sha256="d" * 64,
            max_abs_diff=1.5e-7,
            tolerance_passed=True,
            kernel_ms=0.42,
            total_ms=1.15,
            receipt_id=f"champ_{idx}",
            request_nonce=f"nonce_{idx:08x}",
            timestamp_utc="2026-12-04T06:00:00Z",
        )
        if verify_compute_receipt(rcpt, pem_text)["valid"]:
            valid_ok += 1

        mode = idx % 6
        bad = json.loads(json.dumps(rcpt))
        if mode == 0:
            raw_sig = bytearray.fromhex(bad["signature"]["value"])
            raw_sig[idx % 64] ^= 0x01
            bad["signature"]["value"] = bytes(raw_sig).hex()
        elif mode == 1:
            bad["execution"]["actual_backend"] = "zen5_cpu"
        elif mode == 2:
            bad["execution"]["output_sha256"] = "0" * 64
        elif mode == 3:
            bad["numerical_contract"]["tolerance_passed"] = False
        elif mode == 4:
            bad["signature"]["key_id"] = "0000000000000000"
        else:
            bad["request_nonce"] = f"tampered_{idx}"

        if not verify_compute_receipt(bad, pem_text)["valid"]:
            tampered_rej += 1

    return valid_ok, tampered_rej


def run_apodeixis_10k_championship(
    repo_root: Optional[Path] = None,
    *,
    count: int = 10_000,
    output_dir: Optional[Path] = None,
    use_runtime_key: bool = True,
) -> Dict[str, Any]:
    """Sign + verify 10,000 valid receipts and 10,000 tampered receipts."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    if use_runtime_key:
        seed32, _pub32, pem_text, key_id = load_or_create_runtime_keypair(root)
    else:
        seed32, _pub32, pem_text, key_id = load_or_create_tetrakrator_keypair(root)
    out_dir = Path(output_dir).resolve() if output_dir is not None else (root / "reports")
    out_dir.mkdir(parents=True, exist_ok=True)
    if output_dir is None:
        _atomic_write_json(out_dir / "TETRAKRATOR_RECEIPT_SCHEMA.json", RECEIPT_SCHEMA_DOC)

    t0 = time.perf_counter()
    workers = min(8, max(1, (os.cpu_count() or 4)))
    chunk = (count + workers - 1) // workers
    tasks = []
    pos = 0
    while pos < count:
        n = min(chunk, count - pos)
        tasks.append((pos, n, seed32.hex(), pem_text, key_id))
        pos += n

    valid_accepted = 0
    tampered_rejected = 0
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
        for v_ok, t_rej in pool.map(_champ_worker, tasks):
            valid_accepted += v_ok
            tampered_rejected += t_rej

    guard = ReceiptReplayGuard(max_entries=1024)
    sample = build_signed_compute_receipt(
        seed32=seed32,
        key_id=key_id,
        requested_backend="radeon_dml1",
        actual_backend="radeon_dml1",
        hardware_target="AMD Radeon DirectML Device 1",
        active_providers=["DmlExecutionProvider"],
        fallback_detected=False,
        dtype="float32",
        input_sha256="e" * 64,
        output_sha256="f" * 64,
    )
    first_ok = verify_compute_receipt(sample, pem_text, replay_guard=guard)["valid"]
    replay_rejected = not verify_compute_receipt(sample, pem_text, replay_guard=guard)["valid"]

    elapsed_s = round(time.perf_counter() - t0, 3)
    passed = (valid_accepted == count) and (tampered_rejected == count) and first_ok and replay_rejected
    report = {
        "protocol": "ZKAEDI-TETRAKRATOR-APODEIXIS-V10-1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": passed,
        "valid_receipts_tested": count,
        "valid_receipts_accepted": valid_accepted,
        "tampered_receipts_tested": count,
        "tampered_receipts_rejected": tampered_rejected,
        "replay_first_ok": first_ok,
        "replay_duplicate_rejected": replay_rejected,
        "workers_used": workers,
        "elapsed_s": elapsed_s,
        "key_id": key_id,
        "attestation_boundary": ATTESTATION_NOTICE_V1_1,
    }
    if output_dir is None:
        _atomic_write_json(out_dir / "TETRAKRATOR_APODEIXIS_10K_REPORT.json", report)
    else:
        _atomic_write_json(out_dir / "APODEIXIS_V10_1_10K_REPORT.json", report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI TETRAKRATOR v10.1 SPHRAGIS Receipt & Keyring Tool")
    parser.add_argument("--count", type=int, default=10_000)
    parser.add_argument("--output-dir", default="")
    args = parser.parse_args()
    out_d = Path(args.output_dir) if args.output_dir else (REPO_ROOT / "build" / "v10_1_apodeixis")
    rep = run_apodeixis_10k_championship(count=args.count, output_dir=out_d)
    print(json.dumps(rep, indent=2))
    return 0 if rep.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
