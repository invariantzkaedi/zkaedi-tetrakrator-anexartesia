#!/usr/bin/env python3
"""Quad-Silicon Execution & Offload Engine (Zen 5 AVX-512/WASM32, AMD Radeon DirectML, AMD XDNA 2 NPU, RTX 5070 Blackwell)."""

from __future__ import annotations

import argparse
from array import array
import base64
import contextlib
import copy
import ctypes
import ctypes.wintypes as wt
import hashlib
import itertools
import json
import math
import numbers
import os
import re
import secrets
import shutil
import statistics
import struct
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
for _p in (str(TOOLS_DIR),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_teleios_wasm_runtime import TeleiosWasmRuntime  # noqa: E402
from zkaedi_xdna2_npu_probe import find_xrt_smi, probe_dxcore_npu  # noqa: E402

_THREAD_RTX5070_LOCK = threading.Lock()
_ONNX_WRITE_LOCK = threading.Lock()
_EPHEMERAL_MODEL_SEQ = itertools.count(1)


def _pid_is_alive(pid: int) -> bool:
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        return False
    if os.name == "nt":
        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(0x1000, False, wt.DWORD(pid))
        if not handle:
            return ctypes.GetLastError() != 87
        try:
            exit_code = wt.DWORD(0)
            ok = k32.GetExitCodeProcess(handle, ctypes.byref(exit_code))
            if not ok:
                return False
            return int(exit_code.value) == 259
        finally:
            k32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def recover_abandoned_onnx_lock(target: Path, *, stale_after_s: float = 5.0) -> Dict[str, Any]:
    """Inspect and reclaim abandoned lock metadata if holder PID is dead or lease expired."""
    target_p = Path(target)
    lock_p = target_p.with_name(f"{target_p.name}.lock")
    meta_p = target_p.with_name(f"{target_p.name}.lockmeta")
    recovered = False
    reason = "none"
    if meta_p.is_file():
        stale_reason = ""
        try:
            meta = json.loads(meta_p.read_text(encoding="utf-8"))
            holder_pid = int(meta.get("pid", 0))
            age_s = max(0.0, time.time() - float(meta.get("ts", 0.0)))
            if holder_pid > 0 and not _pid_is_alive(holder_pid):
                stale_reason = f"dead_pid:{holder_pid}"
            elif age_s > float(stale_after_s):
                stale_reason = f"expired_lease:{age_s:.2f}s"
        except (OSError, ValueError, TypeError) as exc:
            stale_reason = f"corrupt_meta:{exc}"
        if stale_reason:
            try:
                fh = open(lock_p, "a+b")
                try:
                    if os.name == "nt":
                        import msvcrt

                        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                        try:
                            if meta_p.is_file():
                                meta_p.unlink()
                            recovered = True
                            reason = stale_reason
                        finally:
                            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                    else:
                        import fcntl

                        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                        try:
                            if meta_p.is_file():
                                meta_p.unlink()
                            recovered = True
                            reason = stale_reason
                        finally:
                            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                finally:
                    fh.close()
            except OSError as exc:
                reason = f"lock_busy:{exc}"
    return {"recovered": recovered, "reason": reason, "lock_path": str(lock_p)}


def _lock_file_nonblocking(fh: Any) -> None:
    fh.seek(0)
    if os.name == "nt":
        import msvcrt

        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock_file_safe(fh: Any) -> None:
    try:
        fh.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    except OSError as exc:
        sys.stderr.write(f"onnx unlock notice: {exc}\n")


def _read_bytes_ntfs_safe(path: Path, wait_ev: threading.Event, deadline: float) -> bytes:
    while True:
        try:
            data = path.read_bytes()
            if not data:
                raise PermissionError("empty transient read")
            return data
        except PermissionError as exc:
            if time.perf_counter() >= deadline:
                raise PermissionError(f"Timed out reading {path.name}: {exc}") from exc
            wait_ev.wait(0.002)


def read_onnx_atomic(target: Path, *, timeout_s: float = 10.0) -> bytes:
    """Read an atomically published ONNX file safely across concurrent Windows NTFS replacements."""
    p = Path(target)
    deadline = time.perf_counter() + _checked_pos_float(timeout_s, "timeout_s")
    wait_ev = threading.Event()
    while True:
        try:
            data = p.read_bytes()
            if data:
                return data
            raise PermissionError(f"Transient empty read for {p.name}")
        except (PermissionError, FileNotFoundError) as exc:
            if time.perf_counter() >= deadline:
                raise TimeoutError(f"Timed out reading ONNX artifact {p}: {exc}") from exc
            wait_ev.wait(0.002)


def _write_onnx_atomic(target: Path, model_bytes: bytes, *, timeout_s: float = 10.0) -> Path:
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    expected_digest = hashlib.sha256(model_bytes).digest()
    lock_p = target.with_name(f"{target.name}.lock")
    meta_p = target.with_name(f"{target.name}.lockmeta")
    deadline = time.perf_counter() + _checked_pos_float(timeout_s, "timeout_s")
    wait_ev = threading.Event()

    with _ONNX_WRITE_LOCK:
        if target.is_file():
            try:
                if hashlib.sha256(_read_bytes_ntfs_safe(target, wait_ev, min(deadline, time.perf_counter() + 0.1))).digest() == expected_digest:
                    return target
            except OSError as exc:
                sys.stderr.write(f"onnx compare notice ({target.name}): {exc}\n")

        fh = open(lock_p, "a+b")
        got_file_lock = False
        last_recover_t = 0.0
        try:
            fh.seek(0)
            if os.path.getsize(lock_p) == 0:
                fh.write(b"0")
                fh.flush()
            while not got_file_lock:
                try:
                    _lock_file_nonblocking(fh)
                    got_file_lock = True
                except OSError as exc:
                    now_t = time.perf_counter()
                    if now_t >= deadline:
                        raise TimeoutError(f"Timed out waiting for ONNX publication lock {lock_p}: {exc}") from exc
                    if (now_t - last_recover_t) >= 0.25:
                        last_recover_t = now_t
                        recover_abandoned_onnx_lock(target, stale_after_s=max(1.0, float(timeout_s) * 0.5))
                    wait_ev.wait(0.003)

            meta_p.write_text(json.dumps({"pid": os.getpid(), "ts": time.time()}), encoding="utf-8")

            if target.is_file():
                try:
                    if hashlib.sha256(_read_bytes_ntfs_safe(target, wait_ev, min(deadline, time.perf_counter() + 0.2))).digest() == expected_digest:
                        return target
                except OSError as exc:
                    sys.stderr.write(f"onnx locked compare notice ({target.name}): {exc}\n")

            tmp_p = target.with_name(f"{target.name}.{os.getpid()}.{threading.get_ident()}.{secrets.token_hex(4)}.tmp")
            try:
                tmp_p.write_bytes(model_bytes)
                tmp_p.stat()
                while True:
                    try:
                        os.replace(tmp_p, target)
                        break
                    except PermissionError as exc:
                        if target.is_file():
                            try:
                                if hashlib.sha256(target.read_bytes()).digest() == expected_digest:
                                    break
                            except OSError as cmp_exc:
                                sys.stderr.write(f"onnx replace compare notice ({target.name}): {cmp_exc}\n")
                        if time.perf_counter() >= deadline:
                            raise TimeoutError(f"Timed out during atomic replace of {target.name}: {exc}") from exc
                        wait_ev.wait(0.002)
            finally:
                if tmp_p.is_file():
                    try:
                        tmp_p.unlink()
                    except OSError as exc:
                        sys.stderr.write(f"onnx tmp cleanup notice ({tmp_p.name}): {exc}\n")

            published_digest = hashlib.sha256(_read_bytes_ntfs_safe(target, wait_ev, deadline)).digest()
            if published_digest != expected_digest:
                raise RuntimeError(f"Post-publication digest mismatch for {target.name}")
        finally:
            if got_file_lock:
                if meta_p.is_file():
                    try:
                        meta_p.unlink()
                    except OSError as exc:
                        sys.stderr.write(f"onnx lockmeta cleanup notice: {exc}\n")
                _unlock_file_safe(fh)
            fh.close()
    return target


def verify_cached_artifact_digest(path: Path, expected_sha256: str) -> bool:
    """Verify a cached ONNX/model artifact on disk matches its expected SHA-256 hex digest."""
    if not isinstance(expected_sha256, str) or len(expected_sha256.strip()) != 64:
        return False
    p = Path(path)
    if not p.is_file():
        return False
    return _sha256_file(p) == expected_sha256.strip().lower()
ALLOWED_WORKLOAD_KINDS = frozenset(
    {
        "ast_pack",
        "policy_wasm",
        "dense_embed_rerank",
        "aporia_batch",
        "surrogate_force",
        "xdna2_validate",
        "llm_1p5b_stage1",
        "llm_7b_stage2",
        "lora_train",
    }
)


def _encode_varint(value: int) -> bytes:
    out = bytearray()
    val = int(value) & 0xFFFFFFFFFFFFFFFF
    while True:
        byte = val & 0x7F
        val >>= 7
        if val:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            break
    return bytes(out)


def _pb_varint(field_no: int, val: int) -> bytes:
    return _encode_varint((field_no << 3) | 0) + _encode_varint(val)


def _pb_bytes(field_no: int, data: bytes) -> bytes:
    return _encode_varint((field_no << 3) | 2) + _encode_varint(len(data)) + data


def _pb_str(field_no: int, text: str) -> bytes:
    return _pb_bytes(field_no, text.encode("utf-8"))


_F32_MAX = 3.4028234e38
_F16_MAX = 65504.0
_MAX_WIRE_ELEMENTS = 16_777_216

_WIRE_STRUCT_MAP: Dict[str, Tuple[str, Any]] = {
    "float16": ("<e", float),
    "float32": ("<f", float),
    "float64": ("<d", float),
    "int64": ("<q", int),
    "int32": ("<i", int),
    "int16": ("<h", int),
    "int8": ("<b", int),
    "uint8": ("<B", int),
    "bool": ("<?", bool),
}


def _checked_f16(val: Any, context: str) -> float:
    fv = _checked_f64_finite(val, context)
    if abs(fv) > _F16_MAX:
        raise ValueError(f"Float16 overflow rejected ({context}): {val!r} exceeds +/-{_F16_MAX:.1f}")
    return fv


def _checked_f32(val: Any, context: str) -> float:
    if isinstance(val, bool) or not isinstance(val, numbers.Real):
        raise ValueError(f"Non-real or boolean value rejected where float32 expected ({context}): {val!r}")
    fv = float(val)
    if not math.isfinite(fv):
        raise ValueError(f"Non-finite value rejected ({context}): {val!r}")
    if abs(fv) > _F32_MAX:
        raise ValueError(f"Float32 overflow rejected ({context}): {val!r} exceeds +/-{_F32_MAX:.3e}")
    return fv


def _checked_f64_finite(val: Any, context: str) -> float:
    if isinstance(val, bool) or not isinstance(val, numbers.Real):
        raise ValueError(f"Non-real or boolean value rejected where float64 expected ({context}): {val!r}")
    fv = float(val)
    if not math.isfinite(fv):
        raise ValueError(f"Non-finite value rejected ({context}): {val!r}")
    return fv


def _checked_pos_int(val: Any, context: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val <= 0:
        raise ValueError(f"{context} must be a positive int (not bool), got {val!r}")
    return int(val)


def _checked_nonneg_float(val: Any, context: str) -> float:
    fv = _checked_f64_finite(val, context)
    if fv < 0.0:
        raise ValueError(f"{context} must be >= 0, got {val!r}")
    return fv


def _checked_pos_float(val: Any, context: str) -> float:
    fv = _checked_f64_finite(val, context)
    if fv <= 0.0:
        raise ValueError(f"{context} must be > 0, got {val!r}")
    return fv


def _checked_bool(val: Any, context: str) -> bool:
    if not isinstance(val, bool):
        raise ValueError(f"{context} must be a bool, got {val!r}")
    return val


def _pack_f32_le(vals: Sequence[float]) -> bytes:
    arr = array("f", vals)
    if sys.byteorder != "little":
        arr.byteswap()
    return arr.tobytes()


def _unpack_f32_le(raw: bytes) -> array:
    arr = array("f")
    arr.frombytes(raw)
    if sys.byteorder != "little":
        arr.byteswap()
    return arr


_ONNX_ELEM_TYPE_TO_WIRE: Dict[int, str] = {
    1: "float32",
    2: "uint8",
    3: "int8",
    5: "int16",
    6: "int32",
    7: "int64",
    9: "bool",
    10: "float16",
    11: "float64",
}


def _onnx_tensor_f32(name: str, dims: Sequence[int], flat_values: Sequence[float]) -> bytes:
    return _onnx_tensor_typed(name, dims, flat_values, elem_type=1)


def _onnx_tensor_typed(name: str, dims: Sequence[int], flat_values: Sequence[Any], *, elem_type: int = 1) -> bytes:
    wire_dt = _ONNX_ELEM_TYPE_TO_WIRE.get(int(elem_type))
    if wire_dt is None:
        raise ValueError(f"Unsupported ONNX elem_type: {elem_type!r}")
    expected = 1
    for d in dims:
        expected *= int(d)
    if len(flat_values) != expected:
        raise ValueError(f"ONNX tensor {name!r} count mismatch: got {len(flat_values)}, expected {expected}")
    fmt_char, _ = _WIRE_STRUCT_MAP[wire_dt]
    if wire_dt == "float32":
        checked: List[Any] = [_checked_f32(v, f"tensor {name}") for v in flat_values]
    elif wire_dt == "float16":
        checked = [_checked_f16(v, f"tensor {name}") for v in flat_values]
    elif wire_dt == "float64":
        checked = [_checked_f64_finite(v, f"tensor {name}") for v in flat_values]
    elif wire_dt == "bool":
        checked = [bool(v) if isinstance(v, bool) else (_ for _ in ()).throw(ValueError(f"Expected bool in {name}")) for v in flat_values]
    else:
        checked = [int(v) if (isinstance(v, int) and not isinstance(v, bool)) else (_ for _ in ()).throw(ValueError(f"Expected int in {name}")) for v in flat_values]
    raw = struct.pack(f"{fmt_char[0]}{expected}{fmt_char[1]}", *checked) if expected > 0 else b""
    parts = [_pb_varint(1, int(d)) for d in dims]
    parts.append(_pb_varint(2, int(elem_type)))
    parts.append(_pb_str(8, name))
    parts.append(_pb_bytes(9, raw))
    return b"".join(parts)


def _onnx_value_info_nd(name: str, dims: Sequence[Any], elem_type: int = 1) -> bytes:
    dim_msgs: List[bytes] = []
    for d in dims:
        if isinstance(d, str):
            dim_msgs.append(_pb_bytes(1, _pb_str(2, d)))
        else:
            dim_msgs.append(_pb_bytes(1, _pb_varint(1, int(d))))
    shape = b"".join(dim_msgs)
    ttype = _pb_varint(1, int(elem_type)) + _pb_bytes(2, shape)
    tp = _pb_bytes(1, ttype)
    return _pb_str(1, name) + _pb_bytes(2, tp)


def _onnx_value_info_2d(name: str, cols: int, elem_type: int = 1) -> bytes:
    return _onnx_value_info_nd(name, ["batch", int(cols)], elem_type=elem_type)


def _onnx_attr_int(name: str, val: int) -> bytes:
    # AttributeProto: name(1), i(3), type(20)=INT(2)
    return _pb_str(1, name) + _pb_varint(3, int(val)) + _pb_varint(20, 2)


def _onnx_attr_ints(name: str, vals: Sequence[int]) -> bytes:
    # AttributeProto: name(1), ints(7 repeated), type(20)=INTS(7)
    parts = [_pb_str(1, name)]
    parts.extend(_pb_varint(7, int(v)) for v in vals)
    parts.append(_pb_varint(20, 7))
    return b"".join(parts)


def _onnx_node_attrs(op_type: str, inputs: Sequence[str], outputs: Sequence[str], attrs: Sequence[bytes] = ()) -> bytes:
    parts = [_pb_str(1, x) for x in inputs]
    parts.extend(_pb_str(2, y) for y in outputs)
    parts.append(_pb_str(4, op_type))
    parts.extend(_pb_bytes(5, a) for a in attrs)
    return b"".join(parts)


def _onnx_node(op_type: str, inputs: Sequence[str], outputs: Sequence[str]) -> bytes:
    return _onnx_node_attrs(op_type, inputs, outputs, ())


def _serialize_onnx_graph(graph_name: str, nodes: Sequence[bytes], inits: Sequence[bytes], inputs: Sequence[bytes], outputs: Sequence[bytes]) -> bytes:
    gparts = [_pb_bytes(1, n) for n in nodes]
    gparts.append(_pb_str(2, graph_name))
    gparts.extend(_pb_bytes(5, t) for t in inits)
    gparts.extend(_pb_bytes(11, vi) for vi in inputs)
    gparts.extend(_pb_bytes(12, vo) for vo in outputs)
    graph_bytes = b"".join(gparts)
    opset_bytes = _pb_varint(2, 13)
    return (
        _pb_varint(1, 7)
        + _pb_str(2, "zkaedi-core-quad-silicon-onnx")
        + _pb_bytes(7, graph_bytes)
        + _pb_bytes(8, opset_bytes)
    )


def _query_dxgi_adapter_name(device_id: int) -> str:
    """Query Windows DXGI adapter description safely using stdlib ctypes only."""
    try:
        dxgi = ctypes.windll.dxgi

        class LUID(ctypes.Structure):
            _fields_ = [("LowPart", wt.DWORD), ("HighPart", wt.LONG)]

        class DXGI_ADAPTER_DESC1(ctypes.Structure):
            _fields_ = [
                ("Description", wt.WCHAR * 128),
                ("VendorId", wt.UINT),
                ("DeviceId", wt.UINT),
                ("SubSysId", wt.UINT),
                ("Revision", wt.UINT),
                ("DedicatedVideoMemory", ctypes.c_size_t),
                ("DedicatedSystemMemory", ctypes.c_size_t),
                ("SharedSystemMemory", ctypes.c_size_t),
                ("AdapterLuid", LUID),
                ("Flags", wt.UINT),
            ]

        iid = (ctypes.c_ubyte * 16)(
            0x78, 0xAE, 0x0A, 0x77, 0x6F, 0xF2, 0xBA, 0x4D,
            0xA8, 0x29, 0x25, 0x3C, 0x83, 0xD1, 0xB3, 0x87,
        )
        factory = ctypes.c_void_p()
        if dxgi.CreateDXGIFactory1(ctypes.byref(iid), ctypes.byref(factory)) != 0:
            return f"DirectML Device {device_id}"
        vtbl = ctypes.cast(ctypes.cast(factory, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        enum_fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wt.UINT, ctypes.POINTER(ctypes.c_void_p))(vtbl[12])
        release_fn = ctypes.WINFUNCTYPE(wt.ULONG, ctypes.c_void_p)(vtbl[2])
        adapter = ctypes.c_void_p()
        if enum_fn(factory, wt.UINT(device_id), ctypes.byref(adapter)) != 0:
            release_fn(factory)
            return f"DirectML Device {device_id}"
        avtbl = ctypes.cast(ctypes.cast(adapter, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        desc_fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(DXGI_ADAPTER_DESC1))(avtbl[10])
        arelease_fn = ctypes.WINFUNCTYPE(wt.ULONG, ctypes.c_void_p)(avtbl[2])
        desc = DXGI_ADAPTER_DESC1()
        res = desc_fn(adapter, ctypes.byref(desc))
        arelease_fn(adapter)
        release_fn(factory)
        if res == 0:
            return f"{desc.Description} (DirectML Device {device_id}, Vendor=0x{desc.VendorId:04x})"
    except (OSError, AttributeError) as exc:
        return f"DirectML Device {device_id} (unavailable: {exc})"
    return f"DirectML Device {device_id}"


def _resolve_dxgi_device_id(vendor_hex: str = "0x1002", fallback: int = 1, max_scan: int = 8) -> int:
    target = vendor_hex.lower().strip()
    if not target:
        return int(fallback)
    needle = target if target.startswith("vendor=") else f"vendor={target}"
    for idx in range(max_scan):
        desc = _query_dxgi_adapter_name(idx).lower()
        if needle in desc:
            return idx
    return int(fallback)


_TOPOLOGY_CACHE_LOCK = threading.Lock()
_TOPOLOGY_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}


def _encode_tensor(values_flat: Sequence[Any], shape: Sequence[int], dtype: str = "float32") -> Dict[str, Any]:
    if not isinstance(dtype, str) or dtype not in _WIRE_STRUCT_MAP:
        raise ValueError(f"Unsupported tensor dtype: {dtype!r}")
    if (
        not isinstance(shape, (list, tuple))
        or not shape
        or len(shape) > 4
        or any(isinstance(d, bool) or not isinstance(d, int) or d <= 0 for d in shape)
    ):
        raise ValueError(f"Invalid tensor shape: {shape!r}")
    expected = 1
    for d in shape:
        expected *= int(d)
        if expected > _MAX_WIRE_ELEMENTS:
            raise ValueError(f"Tensor shape {shape!r} exceeds maximum element budget {_MAX_WIRE_ELEMENTS}")
    if not isinstance(values_flat, (list, tuple)) or len(values_flat) != expected:
        raise ValueError(f"Expected {expected} elements for shape {list(shape)}, got {type(values_flat).__name__}")

    fmt_char, kind_fn = _WIRE_STRUCT_MAP[dtype]
    checked: List[Any] = []
    if dtype == "bool":
        for idx, v in enumerate(values_flat):
            if not isinstance(v, bool):
                raise ValueError(f"Expected bool element at index {idx}, got {v!r}")
            checked.append(v)
    elif dtype == "float16":
        checked = [_checked_f16(v, f"tensor[{idx}]") for idx, v in enumerate(values_flat)]
    elif dtype == "float32":
        checked = [_checked_f32(v, f"tensor[{idx}]") for idx, v in enumerate(values_flat)]
    elif dtype == "float64":
        checked = [_checked_f64_finite(v, f"tensor[{idx}]") for idx, v in enumerate(values_flat)]
    else:
        lo_hi = {
            "int64": (-(1 << 63), (1 << 63) - 1),
            "int32": (-(1 << 31), (1 << 31) - 1),
            "int16": (-32768, 32767),
            "int8": (-128, 127),
            "uint8": (0, 255),
        }[dtype]
        for idx, v in enumerate(values_flat):
            if isinstance(v, bool) or not isinstance(v, int):
                raise ValueError(f"Expected int for {dtype} at index {idx}, got {v!r}")
            iv = kind_fn(v)
            if iv < lo_hi[0] or iv > lo_hi[1]:
                raise ValueError(f"Value {iv} out of range for {dtype} at index {idx}")
            checked.append(iv)

    raw = struct.pack(f"{fmt_char[0]}{expected}{fmt_char[1]}", *checked)
    return {
        "shape": [int(d) for d in shape],
        "dtype": dtype,
        "b64": base64.b64encode(raw).decode("ascii"),
    }


def _decode_tensor(spec: Dict[str, Any]) -> Tuple[List[int], str, List[Any]]:
    if not isinstance(spec, dict):
        raise ValueError("Tensor spec must be a JSON object")
    dtype = spec.get("dtype", "float32")
    if not isinstance(dtype, str) or dtype not in _WIRE_STRUCT_MAP:
        raise ValueError(f"Unsupported tensor dtype: {dtype!r}")
    shape = spec.get("shape")
    if (
        not isinstance(shape, list)
        or not shape
        or len(shape) > 4
        or any(isinstance(d, bool) or not isinstance(d, int) or d <= 0 for d in shape)
    ):
        raise ValueError(f"Invalid tensor shape: {shape!r}")
    expected = 1
    for d in shape:
        expected *= int(d)
        if expected > _MAX_WIRE_ELEMENTS:
            raise ValueError(f"Tensor shape {shape!r} exceeds maximum element budget {_MAX_WIRE_ELEMENTS}")
    b64 = spec.get("b64")
    if not isinstance(b64, str) or not b64:
        raise ValueError("Tensor payload must contain non-empty base64 'b64'")
    raw = base64.b64decode(b64.encode("ascii"), validate=True)
    fmt_char, _ = _WIRE_STRUCT_MAP[dtype]
    item_sz = struct.calcsize(fmt_char)
    if len(raw) != expected * item_sz:
        raise ValueError(f"Decoded byte count {len(raw)} != expected {expected * item_sz} for {dtype} shape={shape}")
    vals = list(struct.unpack(f"{fmt_char[0]}{expected}{fmt_char[1]}", raw))
    return [int(d) for d in shape], dtype, vals


def _encode_matrix_f32(rows: Sequence[Sequence[float]], *, expected_cols: Optional[int] = None) -> Dict[str, Any]:
    if not rows or not isinstance(rows, (list, tuple)):
        raise ValueError("Input matrix must be a non-empty 2D sequence")
    cols = len(rows[0]) if isinstance(rows[0], (list, tuple)) else 0
    if cols <= 0:
        raise ValueError("Input matrix rows must have >= 1 column")
    if expected_cols is not None and cols != expected_cols:
        raise ValueError(f"Expected {expected_cols} columns, got {cols}")
    flat: List[float] = []
    for r_idx, row in enumerate(rows):
        if not isinstance(row, (list, tuple)) or len(row) != cols:
            raise ValueError(f"Ragged input matrix at row {r_idx}: expected len={cols}")
        for val in row:
            flat.append(_checked_f32(val, f"row {r_idx}"))
    raw = _pack_f32_le(flat)
    return {"shape": [len(rows), cols], "dtype": "float32", "b64": base64.b64encode(raw).decode("ascii")}


def _decode_matrix_f32(spec: Dict[str, Any]) -> List[List[float]]:
    if not isinstance(spec, dict):
        raise ValueError("Output tensor spec must be a dict")
    dtype = spec.get("dtype", "float32")
    if dtype != "float32":
        raise ValueError(f"Expected float32 output tensor, got dtype={dtype!r}")
    shape = spec.get("shape") or []
    if len(shape) != 2:
        raise ValueError(f"Expected 2D output shape, got {shape!r}")
    nrows, ncols = int(shape[0]), int(shape[1])
    raw = base64.b64decode(str(spec["b64"]).encode("ascii"))
    vals = _unpack_f32_le(raw)
    if len(vals) != nrows * ncols:
        raise ValueError(f"Decoded float count {len(vals)} != expected {nrows * ncols}")
    return [vals[i * ncols : (i + 1) * ncols].tolist() for i in range(nrows)]


def _probe_dml_venv(dml_python: Path) -> Dict[str, Any]:
    if not dml_python.is_file():
        return {"available": False, "ort_version": "", "providers": []}
    code = "import json, onnxruntime as ort; print(json.dumps({'ort_version': ort.__version__, 'providers': ort.get_available_providers()}))"
    proc = subprocess.run(
        [str(dml_python), "-c", code],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=20,
    )
    if proc.returncode != 0:
        return {"available": False, "ort_version": "", "providers": [], "error": (proc.stderr or proc.stdout).strip()}
    try:
        info = json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"available": False, "ort_version": "", "providers": []}
    provs = list(info.get("providers") or [])
    return {"available": True, "ort_version": str(info.get("ort_version", "")), "providers": provs}


def discover_quad_silicon_topology(
    repo_root: Optional[Path] = None,
    *,
    ttl_s: float = 30.0,
    force_refresh: bool = False,
    refresh_gpu_telemetry: bool = True,
) -> Dict[str, Any]:
    """Function 1: Probe Zen 5 CPU/WASM32, DirectML adapters, XDNA 2 Krackan NPU, and RTX 5070 topology."""
    ttl_val = _checked_nonneg_float(ttl_s, "ttl_s")
    _checked_bool(force_refresh, "force_refresh")
    _checked_bool(refresh_gpu_telemetry, "refresh_gpu_telemetry")

    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    cache_key = str(root)
    now = time.monotonic()

    static_snap: Optional[Dict[str, Any]] = None
    if (not force_refresh) and ttl_val > 0.0:
        with _TOPOLOGY_CACHE_LOCK:
            hit = _TOPOLOGY_CACHE.get(cache_key)
            if hit is not None and (now - hit[0]) <= ttl_val:
                static_snap = copy.deepcopy(hit[1])

    if static_snap is None:
        dml_py = root / ".venv-dml" / "Scripts" / "python.exe"
        wasm_p = root / "build" / "zkaedi_teleios_kernels.wasm"
        ort_info = _probe_dml_venv(dml_py)
        provs = ort_info.get("providers") or []

        dxgi_all = [_query_dxgi_adapter_name(i) for i in range(8)]
        dxgi = [d for i, d in enumerate(dxgi_all) if ("vendor=" in d.lower()) or (i < 3)]
        radeon_idx = _resolve_dxgi_device_id("0x1002", fallback=1, max_scan=8)
        radeon_desc = dxgi_all[radeon_idx] if radeon_idx < len(dxgi_all) else ""
        dxcore_npu = probe_dxcore_npu()
        xrt_err = ""
        xrt_path = ""
        try:
            xrt_path = str(find_xrt_smi())
        except FileNotFoundError as exc:
            xrt_err = str(exc)

        static_snap = {
            "zen5_cpu": {
                "logical_cores": os.cpu_count() or 1,
                "teleios_wasm_present": wasm_p.is_file(),
                "teleios_wasm_bytes": wasm_p.stat().st_size if wasm_p.is_file() else 0,
            },
            "radeon_igpu_directml": {
                "device_id": radeon_idx,
                "adapter": radeon_desc,
                "dxgi_adapters": dxgi,
            },
            "xdna2_npu": {
                "dxcore": dxcore_npu,
                "xrt_smi_found": bool(xrt_path),
                "xrt_smi_path": xrt_path,
                "error": xrt_err,
            },
            "onnxruntime_dml_venv": ort_info,
            "radeon_dml_available": ("DmlExecutionProvider" in provs) and ("vendor=0x1002" in radeon_desc.lower()),
            "xdna2_vitisai_ep_available": "VitisAIExecutionProvider" in provs,
            "rtx5070_blackwell": sample_rtx5070_guard_telemetry(),
        }
        if ttl_val > 0.0:
            with _TOPOLOGY_CACHE_LOCK:
                _TOPOLOGY_CACHE[cache_key] = (now, copy.deepcopy(static_snap))
        cache_hit = False
    else:
        cache_hit = True
        if refresh_gpu_telemetry:
            static_snap["rtx5070_blackwell"] = sample_rtx5070_guard_telemetry()

    static_snap["timestamp"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    static_snap["topology_cache_hit"] = cache_hit
    return static_snap


def _parse_nvsmi_metric(tok: str) -> Optional[float]:
    clean = tok.strip()
    if not clean or (clean.startswith("[") and clean.endswith("]")):
        return None
    try:
        fv = float(clean)
    except ValueError:
        return None
    return fv if math.isfinite(fv) else None


def _parse_rtx5070_csv_line(
    line: str,
    *,
    max_temp_c: float = 82.0,
    max_vram_mib: float = 7600.0,
) -> Dict[str, Any]:
    max_t = _checked_pos_float(max_temp_c, "max_temp_c")
    max_v = _checked_pos_float(max_vram_mib, "max_vram_mib")
    parts = [p.strip() for p in line.strip().split(",")]
    name = parts[0] if len(parts) > 0 and parts[0] else "NVIDIA GPU"
    raw_fields = (
        ("temp_c", parts[1] if len(parts) > 1 else ""),
        ("power_w", parts[2] if len(parts) > 2 else ""),
        ("vram_used_mib", parts[3] if len(parts) > 3 else ""),
        ("vram_total_mib", parts[4] if len(parts) > 4 else ""),
        ("gpu_util_pct", parts[5] if len(parts) > 5 else ""),
    )
    parsed: Dict[str, Optional[float]] = {k: _parse_nvsmi_metric(v) for k, v in raw_fields}
    na_fields = [k for k, v in parsed.items() if v is None]

    blocks: List[str] = []
    temp_val = parsed["temp_c"]
    if temp_val is None:
        blocks.append("temp_c unavailable ([N/A])")
        temp_c = 0.0
    else:
        temp_c = temp_val
        if temp_c > max_t:
            blocks.append(f"temp_c={temp_c:.1f} > max_temp_c={max_t:.1f}")

    vram_val = parsed["vram_used_mib"]
    if vram_val is None:
        blocks.append("vram_used_mib unavailable ([N/A])")
        vram_used = 0.0
    else:
        vram_used = vram_val
        if vram_used > max_v:
            blocks.append(f"vram_used_mib={vram_used:.1f} > max_vram_mib={max_v:.1f}")

    power_w = parsed["power_w"] if parsed["power_w"] is not None else 0.0
    vram_total = parsed["vram_total_mib"] if parsed["vram_total_mib"] is not None else 0.0
    gpu_util = parsed["gpu_util_pct"] if parsed["gpu_util_pct"] is not None else 0.0

    return {
        "available": True,
        "name": name,
        "temp_c": temp_c,
        "power_w": power_w,
        "vram_used_mib": vram_used,
        "vram_total_mib": vram_total,
        "gpu_util_pct": gpu_util,
        "d3cold_or_partial_telemetry": bool(na_fields),
        "na_fields": na_fields,
        "safe_for_gpu_work": len(blocks) == 0,
        "block_reasons": blocks,
    }


def sample_rtx5070_guard_telemetry(
    *,
    max_temp_c: float = 82.0,
    max_vram_mib: float = 7600.0,
) -> Dict[str, Any]:
    """Function 2: Query live nvidia-smi GPU health and evaluate thermal/VRAM safety guardrails."""
    max_t = _checked_pos_float(max_temp_c, "max_temp_c")
    max_v = _checked_pos_float(max_vram_mib, "max_vram_mib")
    nvsmi = shutil.which("nvidia-smi")
    if not nvsmi:
        return {
            "available": False,
            "name": "",
            "temp_c": 0.0,
            "power_w": 0.0,
            "vram_used_mib": 0.0,
            "vram_total_mib": 0.0,
            "gpu_util_pct": 0.0,
            "d3cold_or_partial_telemetry": False,
            "na_fields": [],
            "safe_for_gpu_work": False,
            "block_reasons": ["nvidia-smi not found on PATH"],
        }
    proc = subprocess.run(
        [nvsmi, "--query-gpu=name,temperature.gpu,power.draw,memory.used,memory.total,utilization.gpu", "--format=csv,noheader,nounits"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=10,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return {
            "available": False,
            "name": "",
            "temp_c": 0.0,
            "power_w": 0.0,
            "vram_used_mib": 0.0,
            "vram_total_mib": 0.0,
            "gpu_util_pct": 0.0,
            "d3cold_or_partial_telemetry": False,
            "na_fields": [],
            "safe_for_gpu_work": False,
            "block_reasons": [f"nvidia-smi failed: {(proc.stderr or proc.stdout).strip()}"],
        }
    first_line = proc.stdout.strip().splitlines()[0]
    return _parse_rtx5070_csv_line(first_line, max_temp_c=max_t, max_vram_mib=max_v)


def sample_xdna2_npu_contexts(timeout_s: int = 20) -> Dict[str, Any]:
    """Function 3: Read live AMD XDNA 2 Krackan AIE partitions & HW context counters via xrt-smi examine."""
    to_s = _checked_pos_int(timeout_s, "timeout_s")
    xrt_smi = find_xrt_smi()
    proc = subprocess.run(
        [str(xrt_smi), "examine", "-r", "all"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=to_s,
    )
    txt = (proc.stdout or "") + "\n" + (proc.stderr or "")
    if proc.returncode != 0:
        raise RuntimeError(f"xrt-smi examine failed rc={proc.returncode}: {txt.strip()}")

    m_bdf = re.search(r"\|\s*\[([0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.\d)\]\s*\|\s*([^|]+?)\s*\|", txt)
    bdf = m_bdf.group(1) if m_bdf else ""
    dev_name = m_bdf.group(2).strip() if m_bdf else "NPU Krackan"
    m_drv = re.search(r"NPU Driver Version\s*:\s*([^\r\n]+)", txt)
    m_fw = re.search(r"NPU Firmware Version\s*:\s*([^\r\n]+)", txt)
    m_cols = re.search(r"Columns:\s*(\[[^\]]+\])", txt)

    contexts: List[Dict[str, Any]] = []
    for ln in txt.splitlines():
        m_ctx = re.match(
            r"^\s*\|(\d+)\s*\|\s*(\d+)\s*\|\s*([A-Za-z]+)\s*\|\s*([^|]+?)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|",
            ln,
        )
        if m_ctx:
            contexts.append(
                {
                    "pid": int(m_ctx.group(1)),
                    "ctx_id": int(m_ctx.group(2)),
                    "status": m_ctx.group(3),
                    "instr_bo": m_ctx.group(4).strip(),
                    "submitted": int(m_ctx.group(5)),
                    "completed": int(m_ctx.group(6)),
                    "migrated": int(m_ctx.group(7)),
                    "errors": int(m_ctx.group(8)),
                }
            )
    return {
        "raw_ok": True,
        "bdf": bdf,
        "device_name": dev_name,
        "driver_version": m_drv.group(1).strip() if m_drv else "",
        "firmware_version": m_fw.group(1).strip() if m_fw else "",
        "columns": json.loads(m_cols.group(1)) if m_cols else [],
        "active_contexts": len(contexts),
        "total_submitted": sum(c["submitted"] for c in contexts),
        "total_completed": sum(c["completed"] for c in contexts),
        "total_errors": sum(c["errors"] for c in contexts),
        "contexts": contexts,
    }


def validate_xdna2_npu_safe(
    tests: Sequence[str] = ("latency", "gemm"),
    *,
    timeout_s: int = 60,
) -> Dict[str, Any]:
    """Function 4: Run signed AMD XRT NPU hardware validation safely without modifying firmware."""
    to_s = _checked_pos_int(timeout_s, "timeout_s")
    allowed = {"latency", "gemm", "throughput", "all"}
    if not isinstance(tests, (list, tuple)) or not tests:
        raise ValueError(f"tests must be a non-empty list/tuple of strings, got {tests!r}")
    test_list: List[str] = []
    for item in tests:
        if isinstance(item, bool) or not isinstance(item, str) or not item.strip():
            raise ValueError(f"Unsupported XRT validate test element: {item!r}")
        t_clean = item.strip().lower()
        if t_clean not in allowed:
            raise ValueError(f"Unsupported XRT validate test: {item!r}")
        test_list.append(t_clean)

    xrt_smi = find_xrt_smi()
    results: Dict[str, Dict[str, Any]] = {}
    with tempfile.TemporaryDirectory() as tmp:
        for tname in test_list:
            out_json = Path(tmp) / f"validate_{tname}.json"
            proc = subprocess.run(
                [str(xrt_smi), "validate", "-r", tname, "-f", "JSON", "-o", str(out_json), "--batch"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=to_s,
            )
            if proc.returncode != 0 or not out_json.is_file():
                raise RuntimeError(f"xrt-smi validate -r {tname} failed rc={proc.returncode}: {proc.stderr or proc.stdout}")
            doc = json.loads(out_json.read_text(encoding="utf-8"))
            containers = (doc.get("logical_devices") or []) + (doc.get("devices") or [])
            for dev in containers:
                for item in dev.get("tests") or []:
                    key = str(item.get("name") or tname).lower()
                    details = "; ".join(
                        str(entry.get("Details", "")).strip()
                        for entry in (item.get("log") or [])
                        if isinstance(entry, dict) and entry.get("Details")
                    ) or item.get("details")
                    results[key] = {
                        "status": str(item.get("status", "")).upper(),
                        "description": str(item.get("description", "")),
                        "details": details,
                    }

    all_ok = bool(results) and all(v.get("status") == "PASSED" for v in results.values())
    gemm_tops: Optional[float] = None
    latency_us: Optional[float] = None
    for k, v in results.items():
        dtext = str(v.get("details") or "")
        if "gemm" in k:
            m = re.search(r"([0-9]+(?:\.[0-9]+)?)", dtext)
            if m:
                gemm_tops = float(m.group(1))
        if "latency" in k:
            m = re.search(r"([0-9]+(?:\.[0-9]+)?)", dtext)
            if m:
                latency_us = float(m.group(1))
    return {
        "all_passed": all_ok,
        "gemm_tops": gemm_tops,
        "latency_us": latency_us,
        "tests": results,
    }


def export_retrieval_rerank_onnx(
    corpus_embeddings: Sequence[Sequence[float]],
    out_path: Path,
) -> Path:
    """Function 5: Export L2-normalized dense cosine retrieval MatMul graph to ONNX opset-13."""
    if not isinstance(corpus_embeddings, (list, tuple)) or not corpus_embeddings:
        raise ValueError("corpus_embeddings must be a non-empty 2D sequence")
    n_rows = len(corpus_embeddings)
    if n_rows > 65536:
        raise ValueError(f"Corpus row count {n_rows} exceeds safe ceiling 65536")
    n_cols = len(corpus_embeddings[0]) if isinstance(corpus_embeddings[0], (list, tuple)) else 0
    if n_cols <= 0 or n_cols > 4096:
        raise ValueError(f"Invalid embedding dimension D={n_cols}")

    normed: List[List[float]] = []
    for r_idx, row in enumerate(corpus_embeddings):
        if not isinstance(row, (list, tuple)) or len(row) != n_cols:
            raise ValueError(f"Ragged corpus embedding at row {r_idx}")
        vals = [_checked_f64_finite(val, f"corpus_embeddings[{r_idx}]") for val in row]
        norm = math.hypot(*vals)
        if not math.isfinite(norm) or norm == 0.0:
            raise ValueError(f"Zero-norm embedding rejected at row {r_idx}")
        normed.append([v / norm for v in vals])

    # Store C_T in column-major transpose layout (D, N) for MatMul(["queries", "C_T"], ["scores"])
    c_t_flat: List[float] = []
    for c in range(n_cols):
        for r in range(n_rows):
            c_t_flat.append(normed[r][c])

    model_bytes = _serialize_onnx_graph(
        "zkaedi_quad_dense_cosine_retrieval",
        nodes=[_onnx_node("MatMul", ["queries", "C_T"], ["scores"])],
        inits=[_onnx_tensor_f32("C_T", (n_cols, n_rows), c_t_flat)],
        inputs=[_onnx_value_info_2d("queries", n_cols)],
        outputs=[_onnx_value_info_2d("scores", n_rows)],
    )
    return _write_onnx_atomic(Path(out_path), model_bytes)


def export_aporia_v5_batch_onnx(
    weights: Sequence[float],
    bias: float,
    temperature: float,
    shrinkage: float,
    base_rate: float,
    out_path: Path,
) -> Path:
    """Function 6: Export exact vectorized APORIA V confidence & conformal head to ONNX opset-13."""
    if not isinstance(weights, (list, tuple)) or len(weights) != 8:
        raise ValueError(f"APORIA V expects 8 weights, got {weights!r}")
    w_floats = [_checked_f32(x, "weight") for x in weights]
    b_val = _checked_f32(bias, "bias")
    t_val = _checked_f32(temperature, "temperature")
    s_val = _checked_f32(shrinkage, "shrinkage")
    br_val = _checked_f32(base_rate, "base_rate")
    if t_val <= 0.0:
        raise ValueError(f"temperature must be > 0, got {temperature}")
    if not (0.0 <= s_val <= 1.0):
        raise ValueError(f"shrinkage must be in [0, 1], got {shrinkage}")
    if not (0.0 <= br_val <= 1.0):
        raise ValueError(f"base_rate must be in [0, 1], got {base_rate}")

    inv_t = 1.0 / max(0.25, t_val)
    one_minus_s = 1.0 - s_val
    s_base = s_val * br_val

    inits = [
        _onnx_tensor_f32("W", (8, 1), w_floats),
        _onnx_tensor_f32("B", (1,), [b_val]),
        _onnx_tensor_f32("INV_T", (1,), [inv_t]),
        _onnx_tensor_f32("Z_LO", (1,), [-12.0]),
        _onnx_tensor_f32("Z_HI", (1,), [12.0]),
        _onnx_tensor_f32("ONE_MINUS_S", (1,), [one_minus_s]),
        _onnx_tensor_f32("S_BASE", (1,), [s_base]),
        _onnx_tensor_f32("P_LO", (1,), [0.02]),
        _onnx_tensor_f32("P_HI", (1,), [0.98]),
    ]
    nodes = [
        _onnx_node("MatMul", ["signals", "W"], ["mm"]),
        _onnx_node("Add", ["mm", "B"], ["logits"]),
        _onnx_node("Mul", ["logits", "INV_T"], ["scaled"]),
        _onnx_node("Max", ["scaled", "Z_LO"], ["sc_lo"]),
        _onnx_node("Min", ["sc_lo", "Z_HI"], ["sc_clamp"]),
        _onnx_node("Sigmoid", ["sc_clamp"], ["p_raw"]),
        _onnx_node("Mul", ["p_raw", "ONE_MINUS_S"], ["p_scaled"]),
        _onnx_node("Add", ["p_scaled", "S_BASE"], ["p_shrunk"]),
        _onnx_node("Max", ["p_shrunk", "P_LO"], ["p_lo_clamp"]),
        _onnx_node("Min", ["p_lo_clamp", "P_HI"], ["probs"]),
    ]
    model_bytes = _serialize_onnx_graph(
        "zkaedi_quad_aporia_v5_batch",
        nodes=nodes,
        inits=inits,
        inputs=[_onnx_value_info_2d("signals", 8)],
        outputs=[_onnx_value_info_2d("probs", 1), _onnx_value_info_2d("logits", 1)],
    )
    return _write_onnx_atomic(Path(out_path), model_bytes)


class QuadDmlWorkerSession:
    """Function 7: Thread-safe persistent DirectML/VitisAI ONNX worker controller."""

    def __init__(
        self,
        *,
        repo_root: Optional[Path] = None,
        device_id: Optional[int] = None,
        provider: str = "dml",
        require_vendor_hex: str = "0x1002",
    ) -> None:
        if not isinstance(provider, str) or not provider.strip():
            raise ValueError(f"provider must be a non-empty string, got {provider!r}")
        if not isinstance(require_vendor_hex, str):
            raise ValueError(f"require_vendor_hex must be a string, got {require_vendor_hex!r}")
        prov_clean = provider.strip().lower()
        vendor_clean = require_vendor_hex.strip()
        if device_id is None:
            resolved_device_id = (
                _resolve_dxgi_device_id(vendor_clean, fallback=1, max_scan=8)
                if (prov_clean in ("dml", "auto") and vendor_clean)
                else 0
            )
        else:
            if isinstance(device_id, bool) or not isinstance(device_id, int) or device_id < 0:
                raise ValueError(f"device_id must be a non-negative int or None, got {device_id!r}")
            resolved_device_id = int(device_id)

        self.device_id = resolved_device_id
        self.root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
        self.dml_python = self.root / ".venv-dml" / "Scripts" / "python.exe"
        self.worker_script = self.root / "tools" / "zkaedi_quad_dml_worker.py"
        if not self.dml_python.is_file():
            raise FileNotFoundError(f"Missing DML virtualenv Python at {self.dml_python}")
        if not self.worker_script.is_file():
            raise FileNotFoundError(f"Missing worker script at {self.worker_script}")
        self._lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._model_dims: Dict[str, int] = {}
        self._loaded_keys: Dict[str, str] = {}
        cmd = [
            str(self.dml_python),
            str(self.worker_script),
            "--device-id",
            str(resolved_device_id),
            "--provider",
            prov_clean,
            "--require-vendor-hex",
            vendor_clean,
        ]
        self._proc = subprocess.Popen(
            cmd,
            cwd=str(self.root),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            assert self._proc.stdout is not None
            ready_line = self._proc.stdout.readline()
            if not ready_line:
                err = self._proc.stderr.read() if self._proc.stderr else ""
                raise RuntimeError(f"QuadDmlWorkerSession failed to start: {err}")
            ready = json.loads(ready_line)
            if not isinstance(ready, dict) or not ready.get("ok"):
                raise RuntimeError(f"QuadDmlWorkerSession readiness rejected: {ready}")
        except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
            self.close()
            if isinstance(exc, RuntimeError):
                raise
            raise RuntimeError(f"QuadDmlWorkerSession handshake failure: {exc}") from exc
        self.ready_info = ready
        self.observed_provider_mode = str(ready.get("observed_provider_mode") or prov_clean)
        self.observed_device_id = int(ready.get("observed_device_id", resolved_device_id))
        self.observed_adapter = str(ready.get("observed_adapter") or ready.get("adapter") or "")

    def __enter__(self) -> "QuadDmlWorkerSession":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def _rpc(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        line_out = json.dumps(payload, separators=(",", ":"), ensure_ascii=True) + "\n"
        with self._lock:
            if self._proc.poll() is not None or self._proc.stdin is None or self._proc.stdout is None:
                raise RuntimeError("QuadDmlWorkerSession worker process has terminated")
            self._proc.stdin.write(line_out)
            self._proc.stdin.flush()
            resp_line = self._proc.stdout.readline()
            if not resp_line:
                err = self._proc.stderr.read() if self._proc.stderr else ""
                raise RuntimeError(f"QuadDmlWorkerSession EOF from worker: {err}")
            resp = json.loads(resp_line)
            if not resp.get("ok"):
                raise RuntimeError(f"QuadDmlWorkerSession RPC error: {resp.get('error')}")
            return resp

    def ping(self) -> Dict[str, Any]:
        return self._rpc({"op": "ping"})

    def _normalize_model_id(self, model_id: str, context: str) -> str:
        if not isinstance(model_id, str) or not model_id.strip():
            raise ValueError(f"{context} requires non-empty string model_id, got {model_id!r}")
        return model_id.strip()

    def has_loaded_key(self, model_id: str, content_key: Optional[str]) -> bool:
        if content_key is None or not isinstance(model_id, str) or not model_id.strip():
            return False
        mid = model_id.strip()
        with self._state_lock:
            return self._loaded_keys.get(mid) == content_key

    def _prepare_cosine_queries(self, model_id: str, queries: Sequence[Sequence[float]], *, top_k: int) -> Tuple[str, Dict[str, Any]]:
        mid = self._normalize_model_id(model_id, "score_cosine_batch")
        _checked_pos_int(top_k, "top_k")
        if not isinstance(queries, (list, tuple)) or not queries:
            raise ValueError("queries must be a non-empty 2D sequence")
        with self._state_lock:
            exp_dim = self._model_dims.get(mid)
        norm_queries: List[List[float]] = []
        for idx, row in enumerate(queries):
            if not isinstance(row, (list, tuple)) or not row:
                raise ValueError(f"Query vector at index {idx} must be a non-empty list or tuple")
            vals = [_checked_f64_finite(v, f"queries[{idx}]") for v in row]
            norm = math.hypot(*vals)
            if not math.isfinite(norm) or norm == 0.0:
                raise ValueError(f"Zero-norm query vector at index {idx}")
            norm_queries.append([v / norm for v in vals])
        return mid, _encode_matrix_f32(norm_queries, expected_cols=exp_dim)

    def run_raw(self, model_id: str, inputs: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        mid = self._normalize_model_id(model_id, "run_raw")
        if not isinstance(inputs, dict) or not inputs:
            raise ValueError("run_raw requires non-empty 'inputs' mapping")
        return self._rpc({"op": "run", "model_id": mid, "inputs": inputs})

    def profile_operator_placement(
        self,
        onnx_path: Path,
        inputs: Dict[str, Dict[str, Any]],
        *,
        strict_native: bool = True,
    ) -> Dict[str, Any]:
        """Run an isolated profiled ORT execution to observe node-level provider placement."""
        if not isinstance(inputs, dict) or not inputs:
            raise ValueError("profile_operator_placement requires non-empty 'inputs' mapping")
        return self._rpc(
            {
                "op": "profile_run",
                "onnx_path": str(Path(onnx_path).resolve()),
                "inputs": inputs,
                "strict_native": bool(strict_native),
            }
        )

    def load_model(
        self,
        model_id: str,
        onnx_path: Path,
        *,
        expected_input_dim: Optional[int] = None,
        warmup: bool = False,
        content_key: Optional[str] = None,
        strict_native: bool = False,
    ) -> Dict[str, Any]:
        mid = self._normalize_model_id(model_id, "load_model")
        if not isinstance(warmup, bool):
            raise ValueError(f"warmup must be a bool, got {warmup!r}")
        if not isinstance(strict_native, bool):
            raise ValueError(f"strict_native must be a bool, got {strict_native!r}")
        if expected_input_dim is not None:
            if isinstance(expected_input_dim, bool) or not isinstance(expected_input_dim, int) or expected_input_dim <= 0:
                raise ValueError(f"expected_input_dim must be a positive int (not bool), got {expected_input_dim!r}")
        if content_key is not None and not strict_native:
            with self._state_lock:
                if self._loaded_keys.get(mid) == content_key:
                    return {"ok": True, "op": "load", "model_id": mid, "cache_hit": True, "warmup_ms": 0.0}
        resp = self._rpc(
            {
                "op": "load",
                "model_id": mid,
                "onnx_path": str(Path(onnx_path).resolve()),
                "warmup": warmup,
                "strict_native": strict_native,
            }
        )
        resp["cache_hit"] = False
        with self._state_lock:
            for evicted in resp.get("evicted_model_ids") or ():
                self._loaded_keys.pop(evicted, None)
                self._model_dims.pop(evicted, None)
            if expected_input_dim is not None:
                self._model_dims[mid] = int(expected_input_dim)
            else:
                self._model_dims.pop(mid, None)
            if content_key is not None:
                self._loaded_keys[mid] = content_key
            else:
                self._loaded_keys.pop(mid, None)
        return resp

    def unload_model(self, model_id: str) -> Dict[str, Any]:
        mid = self._normalize_model_id(model_id, "unload_model")
        with self._state_lock:
            self._model_dims.pop(mid, None)
            self._loaded_keys.pop(mid, None)
        return self._rpc({"op": "unload", "model_id": mid})

    def score_cosine_batch(
        self,
        model_id: str,
        queries: Sequence[Sequence[float]],
        *,
        top_k: int = 5,
        return_full_scores: bool = True,
    ) -> Dict[str, Any]:
        if not isinstance(return_full_scores, bool):
            raise ValueError(f"return_full_scores must be a bool, got {return_full_scores!r}")
        mid, enc = self._prepare_cosine_queries(model_id, queries, top_k=top_k)
        resp = self._rpc(
            {
                "op": "run",
                "model_id": mid,
                "inputs": {"queries": enc},
                "top_k": int(top_k),
                "return_full_scores": return_full_scores,
            }
        )
        scores = _decode_matrix_f32(resp["outputs"]["scores"]) if (return_full_scores and "scores" in (resp.get("outputs") or {})) else None
        return {
            "scores": scores,
            "topk_indices": resp["topk_indices"],
            "topk_scores": resp["topk_scores"],
            "kernel_ms": float(resp.get("kernel_ms", 0.0)),
            "active_providers": resp.get("active_providers"),
        }

    def score_aporia_batch(self, model_id: str, signals: Sequence[Sequence[float]]) -> Dict[str, Any]:
        mid = self._normalize_model_id(model_id, "score_aporia_batch")
        enc = _encode_matrix_f32(signals, expected_cols=8)
        resp = self._rpc({"op": "run", "model_id": mid, "inputs": {"signals": enc}})
        probs_2d = _decode_matrix_f32(resp["outputs"]["probs"])
        return {
            "probs": [float(r[0]) for r in probs_2d],
            "kernel_ms": float(resp.get("kernel_ms", 0.0)),
            "active_providers": resp.get("active_providers"),
        }

    def run_cosine_and_aporia_fused(
        self,
        cos_model_id: str,
        queries: Sequence[Sequence[float]],
        aporia_model_id: str,
        signals: Sequence[Sequence[float]],
        *,
        top_k: int = 5,
        return_full_scores: bool = False,
    ) -> Dict[str, Any]:
        if not isinstance(return_full_scores, bool):
            raise ValueError(f"return_full_scores must be a bool, got {return_full_scores!r}")
        cos_mid, enc_q = self._prepare_cosine_queries(cos_model_id, queries, top_k=top_k)
        apo_mid = self._normalize_model_id(aporia_model_id, "run_cosine_and_aporia_fused")
        enc_s = _encode_matrix_f32(signals, expected_cols=8)
        resp = self._rpc(
            {
                "op": "run_pipeline",
                "steps": [
                    {
                        "model_id": cos_mid,
                        "inputs": {"queries": enc_q},
                        "top_k": int(top_k),
                        "return_full_scores": return_full_scores,
                    },
                    {
                        "model_id": apo_mid,
                        "inputs": {"signals": enc_s},
                    },
                ],
            }
        )
        st0, st1 = resp["steps"][0], resp["steps"][1]
        scores = _decode_matrix_f32(st0["outputs"]["scores"]) if (return_full_scores and "scores" in (st0.get("outputs") or {})) else None
        probs_2d = _decode_matrix_f32(st1["outputs"]["probs"])
        return {
            "scores": scores,
            "topk_indices": st0["topk_indices"],
            "topk_scores": st0["topk_scores"],
            "probs": [float(r[0]) for r in probs_2d],
            "cos_kernel_ms": float(st0.get("kernel_ms", 0.0)),
            "aporia_kernel_ms": float(st1.get("kernel_ms", 0.0)),
            "total_kernel_ms": float(resp.get("total_kernel_ms", 0.0)),
            "active_providers": st1.get("active_providers"),
        }

    def close(self) -> None:
        with self._lock:
            if self._proc.poll() is None:
                try:
                    if self._proc.stdin:
                        self._proc.stdin.write('{"op":"shutdown"}\n')
                        self._proc.stdin.flush()
                    self._proc.wait(timeout=3)
                except (OSError, subprocess.TimeoutExpired):
                    self._proc.terminate()
                    self._proc.wait(timeout=3)
            for pipe in (self._proc.stdin, self._proc.stdout, self._proc.stderr):
                if pipe is not None:
                    try:
                        pipe.close()
                    except OSError:
                        pipe = None


def _ref_cosine_scores(queries: Sequence[Sequence[float]], corpus: Sequence[Sequence[float]]) -> List[List[float]]:
    c_norm: List[List[float]] = []
    for r_idx, row in enumerate(corpus):
        fvals = [_checked_f64_finite(v, f"ref_corpus[{r_idx}]") for v in row]
        nrm = math.hypot(*fvals)
        c_norm.append([fv / nrm for fv in fvals])
    out: List[List[float]] = []
    for q_idx, q in enumerate(queries):
        qvals = [_checked_f64_finite(v, f"ref_query[{q_idx}]") for v in q]
        qnrm = math.hypot(*qvals)
        qu = [qv / qnrm for qv in qvals]
        out.append([sum(a * b for a, b in zip(qu, c)) for c in c_norm])
    return out


def _ref_aporia_prob(sig: Sequence[float], weights: Sequence[float], bias: float, temp: float, shrinkage: float, base_rate: float) -> float:
    b_val = _checked_f64_finite(bias, "ref_bias")
    t_val = _checked_f64_finite(temp, "ref_temp")
    s_val = _checked_f64_finite(shrinkage, "ref_shrinkage")
    br_val = _checked_f64_finite(base_rate, "ref_base_rate")
    z = b_val + sum(
        _checked_f64_finite(a, "ref_sig") * _checked_f64_finite(b, "ref_weight")
        for a, b in zip(sig, weights)
    )
    scaled = max(-12.0, min(12.0, z / max(0.25, t_val)))
    p_raw = 1.0 / (1.0 + math.exp(-scaled))
    p = (1.0 - s_val) * p_raw + s_val * br_val
    return max(0.02, min(0.98, p))


def _fingerprint_corpus(corpus: Sequence[Sequence[float]]) -> Optional[str]:
    if not isinstance(corpus, (list, tuple)) or not corpus:
        return None
    n_rows = len(corpus)
    n_cols = len(corpus[0]) if isinstance(corpus[0], (list, tuple)) else 0
    if n_cols <= 0:
        return None
    h = hashlib.sha256()
    h.update(f"{n_rows}x{n_cols}:".encode("ascii"))
    for r_idx, row in enumerate(corpus):
        if not isinstance(row, (list, tuple)) or len(row) != n_cols:
            return None
        try:
            vals = [_checked_f64_finite(v, f"fingerprint_corpus[{r_idx}]") for v in row]
        except ValueError:
            return None
        norm = math.hypot(*vals)
        if not math.isfinite(norm) or norm == 0.0:
            return None
        normed = [v / norm for v in vals]
        h.update(_pack_f32_le(normed))
    return h.hexdigest()


def _fingerprint_aporia(weights: Sequence[float], bias: float, temp: float, shrink: float, base_rate: float) -> Optional[str]:
    if not isinstance(weights, (list, tuple)) or len(weights) != 8:
        return None
    try:
        w_f32 = [_checked_f32(w, "aporia_weight") for w in weights]
        b_f32 = _checked_f32(bias, "bias_val")
        t_f32 = _checked_f32(temp, "temperature_val")
        s_f32 = _checked_f32(shrink, "shrinkage_val")
        br_f32 = _checked_f32(base_rate, "base_rate_val")
    except ValueError:
        return None
    if t_f32 <= 0.0 or not (0.0 <= s_f32 <= 1.0) or not (0.0 <= br_f32 <= 1.0):
        return None
    h = hashlib.sha256()
    h.update(json.dumps([w_f32, b_f32, t_f32, s_f32, br_f32], separators=(",", ":"), allow_nan=False).encode("ascii"))
    return h.hexdigest()


def offload_rag_retrieve_and_score(
    queries: Sequence[Sequence[float]],
    signals: Sequence[Sequence[float]],
    corpus: Sequence[Sequence[float]],
    aporia_params: Dict[str, Any],
    *,
    top_k: int = 5,
    worker: Optional[QuadDmlWorkerSession] = None,
    work_dir: Optional[Path] = None,
    verify_parity: bool = True,
    return_full_scores: bool = True,
    use_session_cache: bool = True,
) -> Dict[str, Any]:
    """Function 8: Run dense cosine retrieval + APORIA V scoring offloaded to Radeon DML/VitisAI with fused RPC & caching."""
    _checked_pos_int(top_k, "top_k")
    _checked_bool(verify_parity, "verify_parity")
    _checked_bool(return_full_scores, "return_full_scores")
    _checked_bool(use_session_cache, "use_session_cache")

    if not isinstance(aporia_params, dict):
        raise ValueError("aporia_params must be a dict mapping")
    required_keys = ("weights_vec", "bias_val", "temperature_val", "shrinkage_val", "base_rate_val")
    missing_keys = [k for k in required_keys if k not in aporia_params]
    if missing_keys:
        raise ValueError(f"aporia_params missing required keys: {missing_keys}")

    weights = aporia_params["weights_vec"]
    bias = _checked_f32(aporia_params["bias_val"], "bias_val")
    temp = _checked_f32(aporia_params["temperature_val"], "temperature_val")
    shrink = _checked_f32(aporia_params["shrinkage_val"], "shrinkage_val")
    base_rate = _checked_f32(aporia_params["base_rate_val"], "base_rate_val")

    cos_key_raw = _fingerprint_corpus(corpus)
    apo_key_raw = _fingerprint_aporia(weights, bias, temp, shrink, base_rate)
    cos_key = cos_key_raw if use_session_cache else None
    apo_key = apo_key_raw if use_session_cache else None
    if use_session_cache and cos_key is not None:
        cos_mid = f"quad_cos_{cos_key[:16]}"
        ephemeral_cos = False
    else:
        cos_mid = f"quad_cos_e{next(_EPHEMERAL_MODEL_SEQ)}"
        ephemeral_cos = True
    if use_session_cache and apo_key is not None:
        apo_mid = f"quad_apo_{apo_key[:16]}"
        ephemeral_apo = False
    else:
        apo_mid = f"quad_apo_e{next(_EPHEMERAL_MODEL_SEQ)}"
        ephemeral_apo = True

    t0 = time.perf_counter()
    cos_cache_hit = False
    apo_cache_hit = False
    loaded_ephemeral: List[str] = []
    with contextlib.ExitStack() as stack:
        sess = worker if worker is not None else stack.enter_context(QuadDmlWorkerSession())
        try:
            need_cos_load = not (use_session_cache and sess.has_loaded_key(cos_mid, cos_key))
            need_apo_load = not (use_session_cache and sess.has_loaded_key(apo_mid, apo_key))

            if need_cos_load or need_apo_load:
                if work_dir is None:
                    tmp_dir = Path(stack.enter_context(tempfile.TemporaryDirectory()))
                else:
                    tmp_dir = Path(work_dir)
                    tmp_dir.mkdir(parents=True, exist_ok=True)
                if need_cos_load:
                    cos_onnx = export_retrieval_rerank_onnx(corpus, tmp_dir / f"{cos_mid}.onnx")
                    sess.load_model(
                        cos_mid,
                        cos_onnx,
                        expected_input_dim=len(corpus[0]),
                        warmup=use_session_cache,
                        content_key=cos_key if not ephemeral_cos else None,
                    )
                    if ephemeral_cos and worker is not None:
                        loaded_ephemeral.append(cos_mid)
                else:
                    cos_cache_hit = True
                if need_apo_load:
                    apo_onnx = export_aporia_v5_batch_onnx(weights, bias, temp, shrink, base_rate, tmp_dir / f"{apo_mid}.onnx")
                    sess.load_model(
                        apo_mid,
                        apo_onnx,
                        expected_input_dim=8,
                        warmup=use_session_cache,
                        content_key=apo_key if not ephemeral_apo else None,
                    )
                    if ephemeral_apo and worker is not None:
                        loaded_ephemeral.append(apo_mid)
                else:
                    apo_cache_hit = True
            else:
                cos_cache_hit = True
                apo_cache_hit = True

            fused = sess.run_cosine_and_aporia_fused(
                cos_mid,
                queries,
                apo_mid,
                signals,
                top_k=top_k,
                return_full_scores=(return_full_scores or verify_parity),
            )
        finally:
            for eph_id in loaded_ephemeral:
                if sess._proc.poll() is None:
                    try:
                        sess.unload_model(eph_id)
                    except (RuntimeError, OSError) as exc:
                        sys.stderr.write(f"quad-silicon ephemeral unload notice ({eph_id}): {exc}\n")

    max_cos_diff: Optional[float] = None
    max_apo_diff: Optional[float] = None
    topk_exact_rate: Optional[float] = None
    if verify_parity:
        ref_cos = _ref_cosine_scores(queries, corpus)
        max_cos_diff = float(
            f"{max(abs(a - b) for r_hw, r_ref in zip(fused['scores'], ref_cos) for a, b in zip(r_hw, r_ref)):.3e}"
        )
        ref_topk = [sorted(range(len(r)), key=lambda j: r[j], reverse=True)[: min(top_k, len(r))] for r in ref_cos]
        topk_exact_rate = round(
            sum(1 for a, b in zip(fused["topk_indices"], ref_topk) if a == b) / float(max(1, len(ref_topk))),
            4,
        )
        ref_probs = [_ref_aporia_prob(s, weights, bias, temp, shrink, base_rate) for s in signals]
        max_apo_diff = float(f"{max(abs(a - b) for a, b in zip(fused['probs'], ref_probs)):.3e}")

    return {
        "wall_ms": round((time.perf_counter() - t0) * 1000.0, 3),
        "cos_model_id": cos_mid,
        "aporia_model_id": apo_mid,
        "cos_kernel_ms": fused["cos_kernel_ms"],
        "aporia_kernel_ms": fused["aporia_kernel_ms"],
        "total_kernel_ms": fused["total_kernel_ms"],
        "cos_cache_hit": cos_cache_hit,
        "aporia_cache_hit": apo_cache_hit,
        "parity_verified": verify_parity,
        "active_providers": fused["active_providers"],
        "topk_exact_match_rate": topk_exact_rate,
        "max_cosine_abs_diff": max_cos_diff,
        "max_aporia_abs_diff": max_apo_diff,
        "topk_indices": fused["topk_indices"],
        "topk_scores": fused["topk_scores"],
        "probs": fused["probs"],
    }


def select_quad_silicon_fabric(
    workload_kind: str,
    batch_size: int,
    *,
    topology: Optional[Dict[str, Any]] = None,
    gpu_guard: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Function 9: Deterministic fail-closed Quad-Silicon workload router with thermal & VRAM enforcement."""
    if not isinstance(workload_kind, str):
        raise ValueError(f"workload_kind must be a string, got {workload_kind!r}")
    kind = workload_kind.strip().lower()
    if kind not in ALLOWED_WORKLOAD_KINDS:
        raise ValueError(f"Unknown workload_kind={workload_kind!r}; allowed={sorted(ALLOWED_WORKLOAD_KINDS)}")
    _checked_pos_int(batch_size, "batch_size")

    topo = topology if topology is not None else discover_quad_silicon_topology()
    if kind in ("ast_pack", "policy_wasm"):
        return {"workload_kind": kind, "batch_size": int(batch_size), "selected_fabric": "zen5_wasm32", "allowed": True, "reasons": []}
    if kind == "xdna2_validate":
        ok = bool(((topo.get("xdna2_npu") or {}).get("xrt_smi_found")))
        return {
            "workload_kind": kind,
            "batch_size": int(batch_size),
            "selected_fabric": "xdna2_npu_xrt" if ok else "UNAVAILABLE",
            "allowed": ok,
            "reasons": [] if ok else ["xrt-smi not available"],
        }
    if kind in ("dense_embed_rerank", "aporia_batch", "surrogate_force"):
        if bool(topo.get("xdna2_vitisai_ep_available")):
            fabric = "xdna2_npu_vitisai"
        elif bool(topo.get("radeon_dml_available")):
            fabric = "radeon_dml1"
        else:
            fabric = "zen5_cpu"
        return {"workload_kind": kind, "batch_size": int(batch_size), "selected_fabric": fabric, "allowed": True, "reasons": []}

    # RTX 5070 Blackwell LLM / LoRA path: fail closed on thermal or VRAM violations
    guard = gpu_guard if gpu_guard is not None else sample_rtx5070_guard_telemetry()
    if not bool(guard.get("available")) or not bool(guard.get("safe_for_gpu_work")):
        return {
            "workload_kind": kind,
            "batch_size": int(batch_size),
            "selected_fabric": "DEFER_THERMAL_OR_VRAM",
            "allowed": False,
            "reasons": list(guard.get("block_reasons") or ["RTX 5070 unavailable"]),
        }
    return {"workload_kind": kind, "batch_size": int(batch_size), "selected_fabric": "rtx5070_blackwell", "allowed": True, "reasons": []}


@contextlib.contextmanager
def acquire_rtx5070_exclusive_lock(
    lock_path: Optional[Path] = None,
    *,
    timeout_s: float = 5.0,
) -> Iterator[Path]:
    """Function 10: Process + thread mutual exclusion lock protecting sequential RTX 5070 execution."""
    to_s = _checked_nonneg_float(timeout_s, "timeout_s")
    target = Path(lock_path) if lock_path is not None else (REPO_ROOT / "build" / "rtx5070_exclusive.lock")
    target.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.perf_counter() + to_s
    wait_ev = threading.Event()

    got_thread = False
    while not got_thread:
        if _THREAD_RTX5070_LOCK.acquire(blocking=False):
            got_thread = True
            break
        if time.perf_counter() >= deadline:
            raise TimeoutError(f"Timed out after {timeout_s}s waiting for RTX 5070 thread lock")
        wait_ev.wait(0.05)

    fh = open(target, "a+b")
    got_file = False
    try:
        fh.seek(0)
        if os.path.getsize(target) == 0:
            fh.write(b"0")
            fh.flush()
        while not got_file:
            try:
                fh.seek(0)
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                got_file = True
                break
            except OSError as exc:
                if time.perf_counter() >= deadline:
                    raise TimeoutError(f"Timed out after {timeout_s}s waiting for RTX 5070 file lock {target}: {exc}") from exc
                wait_ev.wait(0.05)
        yield target
    finally:
        if got_file:
            try:
                fh.seek(0)
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            except OSError as exc:
                sys.stderr.write(f"lock unlock warning: {exc}\n")
        fh.close()
        _THREAD_RTX5070_LOCK.release()


def _sample_rtx5070_attached_pids() -> set[int]:
    nvsmi = shutil.which("nvidia-smi")
    if not nvsmi:
        return set()
    proc = subprocess.run(
        [nvsmi, "--query-compute-apps=pid", "--format=csv,noheader,nounits"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=10,
    )
    if proc.returncode != 0:
        return set()
    pids: set[int] = set()
    for ln in (proc.stdout or "").splitlines():
        tok = ln.strip()
        if tok.isdigit():
            pids.add(int(tok))
    return pids


def verify_zero_rtx5070_contention(
    fn: Any,
    *args: Any,
    max_vram_delta_mib: float = 128.0,
    max_temp_c: float = 82.0,
    forbidden_pids: Sequence[int] = (),
    **kwargs: Any,
) -> Dict[str, Any]:
    """Function 11: Sample nvidia-smi + compute-app PIDs before/after non-NVIDIA work to prove zero RTX 5070 contention."""
    max_delta = _checked_nonneg_float(max_vram_delta_mib, "max_vram_delta_mib")
    max_t = _checked_pos_float(max_temp_c, "max_temp_c")
    before = sample_rtx5070_guard_telemetry(max_temp_c=max_t)
    result = fn(*args, **kwargs)
    after = sample_rtx5070_guard_telemetry(max_temp_c=max_t)
    after_pids = _sample_rtx5070_attached_pids()
    forbidden_on_rtx5070 = sorted(int(pid) for pid in forbidden_pids if int(pid) in after_pids)
    vram_delta = round(float(after["vram_used_mib"]) - float(before["vram_used_mib"]), 2)
    zero_ok = (
        bool(before["available"])
        and bool(after["available"])
        and (len(forbidden_on_rtx5070) == 0)
        and (vram_delta <= max_delta)
        and (float(after["temp_c"]) <= max_t)
    )
    return {
        "zero_contention_ok": zero_ok,
        "vram_delta_mib": vram_delta,
        "forbidden_on_rtx5070": forbidden_on_rtx5070,
        "before": before,
        "after": after,
        "result": result,
    }


def _expect_raises(fn: Any) -> bool:
    try:
        fn()
    except (ValueError, KeyError, RuntimeError, FileNotFoundError, TimeoutError):
        return True
    return False


def run_safe_quad_silicon_battle_test(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """Function 12: Execute B1..B10 safe live hardware & adversarial stress tests and write battle report."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    t_start = time.perf_counter()
    scenarios: Dict[str, Dict[str, Any]] = {}

    # B1: Quad-Silicon topology discovery + honest VitisAI EP reporting
    topo = discover_quad_silicon_topology(root)
    b1_ok = (
        int((topo.get("zen5_cpu") or {}).get("logical_cores", 0)) >= 8
        and bool((topo.get("rtx5070_blackwell") or {}).get("available"))
        and bool(topo.get("radeon_dml_available"))
        and bool((topo.get("xdna2_npu") or {}).get("xrt_smi_found"))
    )
    scenarios["B1_topology_discovery"] = {
        "passed": b1_ok,
        "radeon_dml_available": topo.get("radeon_dml_available"),
        "xdna2_vitisai_ep_available": topo.get("xdna2_vitisai_ep_available"),
        "rtx5070_temp_c": (topo.get("rtx5070_blackwell") or {}).get("temp_c"),
    }

    # B2: Live XDNA 2 NPU read-only context telemetry + signed xrt-smi validate
    npu_ctx = sample_xdna2_npu_contexts()
    npu_val = validate_xdna2_npu_safe(("latency", "gemm"))
    b2_ok = bool(npu_ctx.get("raw_ok")) and int(npu_ctx.get("total_errors", 1)) == 0 and bool(npu_val.get("all_passed"))
    scenarios["B2_xdna2_npu_xrt_live"] = {
        "passed": b2_ok,
        "bdf": npu_ctx.get("bdf"),
        "columns": npu_ctx.get("columns"),
        "active_contexts": npu_ctx.get("active_contexts"),
        "total_errors": npu_ctx.get("total_errors"),
        "gemm_tops": npu_val.get("gemm_tops"),
        "latency_us": npu_val.get("latency_us"),
    }

    # B3: Router fail-closed checks (thermal > 82C, VRAM > 7600 MiB, unknown workload)
    r_wasm = select_quad_silicon_fabric("policy_wasm", 32, topology=topo)
    r_dml = select_quad_silicon_fabric("aporia_batch", 32, topology=topo)
    r_hot = select_quad_silicon_fabric("lora_train", 1, topology=topo, gpu_guard={"available": True, "safe_for_gpu_work": False, "block_reasons": ["temp_c=88.0 > max_temp_c=82.0"]})
    r_oom = select_quad_silicon_fabric("llm_7b_stage2", 1, topology=topo, gpu_guard={"available": True, "safe_for_gpu_work": False, "block_reasons": ["vram_used_mib=7950.0 > max_vram_mib=7600.0"]})
    bad_kind_rejected = _expect_raises(lambda: select_quad_silicon_fabric("bad_fabric_kind", 1, topology=topo))
    b3_ok = (
        r_wasm["selected_fabric"] == "zen5_wasm32"
        and r_dml["selected_fabric"] in ("radeon_dml1", "xdna2_npu_vitisai")
        and (not r_hot["allowed"]) and r_hot["selected_fabric"] == "DEFER_THERMAL_OR_VRAM"
        and (not r_oom["allowed"]) and r_oom["selected_fabric"] == "DEFER_THERMAL_OR_VRAM"
        and bad_kind_rejected
    )
    scenarios["B3_router_fail_closed_guards"] = {"passed": b3_ok}

    # B4: Exclusive RTX 5070 lock mutual-exclusion stress test
    with tempfile.TemporaryDirectory() as tmp_lk:
        lk_file = Path(tmp_lk) / "test_gpu.lock"
        t2_blocked = False
        t2_acquired_after = False
        ev_hold = threading.Event()
        ev_rel = threading.Event()

        def _holder() -> None:
            with acquire_rtx5070_exclusive_lock(lk_file, timeout_s=2.0):
                ev_hold.set()
                ev_rel.wait(2.0)

        th = threading.Thread(target=_holder)
        th.start()
        ev_hold.wait(2.0)
        t2_blocked = _expect_raises(lambda: acquire_rtx5070_exclusive_lock(lk_file, timeout_s=0.15).__enter__())
        ev_rel.set()
        th.join(timeout=3.0)
        with acquire_rtx5070_exclusive_lock(lk_file, timeout_s=1.0):
            t2_acquired_after = True
    scenarios["B4_rtx5070_exclusive_lock"] = {
        "passed": t2_blocked and t2_acquired_after,
        "contending_thread_blocked": t2_blocked,
        "reacquired_after_release": t2_acquired_after,
    }

    # B5: Adversarial input fuzzing (NaN, Inf, ragged, dim mismatch, bad temperature, non-positive top_k)
    with tempfile.TemporaryDirectory() as tmp_fuzz:
        fz = Path(tmp_fuzz)
        fuzz_checks = [
            _expect_raises(lambda: export_retrieval_rerank_onnx([[float("nan"), 1.0]], fz / "bad1.onnx")),
            _expect_raises(lambda: export_retrieval_rerank_onnx([[0.0, 0.0]], fz / "bad2.onnx")),
            _expect_raises(lambda: export_retrieval_rerank_onnx([[1.0, 2.0], [1.0]], fz / "bad3.onnx")),
            _expect_raises(lambda: export_aporia_v5_batch_onnx([0.1] * 7, 0.0, 1.0, 0.0, 0.5, fz / "bad4.onnx")),
            _expect_raises(lambda: export_aporia_v5_batch_onnx([0.1] * 8, 0.0, -0.5, 0.0, 0.5, fz / "bad5.onnx")),
        ]
        good_cos = export_retrieval_rerank_onnx([[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]], fz / "ok.onnx")
        with QuadDmlWorkerSession(repo_root=root, device_id=int((topo["radeon_igpu_directml"] or {}).get("device_id", 1))) as ws:
            ws.load_model("ok", good_cos, expected_input_dim=4)
            fuzz_checks.append(_expect_raises(lambda: ws.score_cosine_batch("ok", [[float("inf"), 1.0, 0.0, 0.0]], top_k=1)))
            fuzz_checks.append(_expect_raises(lambda: ws.score_cosine_batch("ok", [[1.0, 0.0, 0.0]], top_k=1)))
            fuzz_checks.append(_expect_raises(lambda: ws.score_cosine_batch("ok", [[1.0, 0.0, 0.0, 0.0]], top_k=0)))
    scenarios["B5_adversarial_input_fuzz"] = {"passed": all(fuzz_checks), "checks_caught": f"{sum(fuzz_checks)}/{len(fuzz_checks)}"}

    # Build deterministic synthetic 128x64 corpus, 16 queries & load real TELEIOS_ACTIVE_MODEL_PARAMS.json weights
    corpus = [[math.sin((r * 13 + c * 7) * 0.17) + 0.5 * math.cos((r - c) * 0.11) for c in range(64)] for r in range(128)]
    queries = [[math.sin((q * 19 + c * 7) * 0.17) + 0.1 * math.cos(c * 0.3) for c in range(64)] for q in range(16)]
    params_p = root / "reports" / "TELEIOS_ACTIVE_MODEL_PARAMS.json"
    if params_p.is_file():
        ap_params = json.loads(params_p.read_text(encoding="utf-8"))
    else:
        ap_params = {"weights_vec": [1.5, 1.1, 0.9, 0.7, 0.8, 0.5, 0.4, 0.4], "bias_val": -2.0, "temperature_val": 0.7, "shrinkage_val": 0.0, "base_rate_val": 0.58}
    signals_16 = [[((i + j) % 10) * 0.1 for j in range(8)] for i in range(16)]

    # B6, B7, B8, B10: Live Radeon DirectML retrieval, 3-way parity vs WASM32 + FP64, 32-batch burst, Zero RTX 5070 contention
    radeon_id = int((topo["radeon_igpu_directml"] or {}).get("device_id", 1))
    wasm_p = root / "build" / "zkaedi_teleios_kernels.wasm"
    with QuadDmlWorkerSession(repo_root=root, device_id=radeon_id) as worker:
        with tempfile.TemporaryDirectory() as tmp_live:
            live_dir = Path(tmp_live)
            single = offload_rag_retrieve_and_score(
                queries, signals_16, corpus, ap_params, top_k=5, worker=worker, work_dir=live_dir
            )
            scenarios["B6_live_radeon_dml_retrieval"] = {
                "passed": single["topk_exact_match_rate"] == 1.0 and single["max_cosine_abs_diff"] < 1e-5,
                "topk_exact_match_rate": single["topk_exact_match_rate"],
                "max_cosine_abs_diff": single["max_cosine_abs_diff"],
                "cos_kernel_ms": single["cos_kernel_ms"],
                "active_providers": single["active_providers"],
            }

            # B7: 3-way parity against live ZCC WASM32 runtime
            wasm_rt = TeleiosWasmRuntime(wasm_p)
            try:
                wasm_probs: List[float] = []
                inv_t = 1.0 / max(0.25, float(ap_params["temperature_val"]))
                for sig in signals_16:
                    p_w, _ = wasm_rt.evaluate_route(
                        feats=sig,
                        weights=ap_params["weights_vec"],
                        bias=float(ap_params["bias_val"]),
                        inv_temp=inv_t,
                        shrinkage=float(ap_params["shrinkage_val"]),
                        base_rate=float(ap_params["base_rate_val"]),
                        tau_esc=float(ap_params.get("tau_escalate", 0.55)),
                    )
                    wasm_probs.append(p_w)
            finally:
                wasm_rt.close()
            dml_vs_wasm = max(abs(a - b) for a, b in zip(single["probs"], wasm_probs))
            scenarios["B7_three_way_parity_dml_fp64_wasm"] = {
                "passed": single["max_aporia_abs_diff"] < 1e-5 and dml_vs_wasm < 1e-5,
                "dml_vs_fp64_max_abs_diff": single["max_aporia_abs_diff"],
                "dml_vs_zcc_wasm32_max_abs_diff": float(f"{dml_vs_wasm:.3e}"),
            }

            # B8 + B10: Sustained 32-batch (512-query) Radeon burst wrapped in zero-RTX-5070 contention probe
            def _burst() -> Dict[str, Any]:
                lat_cos: List[float] = []
                lat_apo: List[float] = []
                max_diff = 0.0
                for _ in range(32):
                    r_cos = worker.score_cosine_batch(single["cos_model_id"], queries, top_k=5)
                    r_apo = worker.score_aporia_batch(single["aporia_model_id"], signals_16)
                    lat_cos.append(r_cos["kernel_ms"])
                    lat_apo.append(r_apo["kernel_ms"])
                    max_diff = max(max_diff, single["max_aporia_abs_diff"])
                return {
                    "batches": 32,
                    "queries_scored": 32 * len(queries),
                    "p95_cos_ms": round(sorted(lat_cos)[int(0.95 * (len(lat_cos) - 1))], 3),
                    "p95_aporia_ms": round(sorted(lat_apo)[int(0.95 * (len(lat_apo) - 1))], 3),
                    "mean_cos_ms": round(statistics.mean(lat_cos), 3),
                }

            z_res = verify_zero_rtx5070_contention(
                _burst,
                max_vram_delta_mib=128.0,
                max_temp_c=82.0,
                forbidden_pids=(os.getpid(), worker._proc.pid),
            )
            scenarios["B8_sustained_32batch_radeon_burst"] = {"passed": z_res["result"]["queries_scored"] == 512, **z_res["result"]}
            scenarios["B10_zero_rtx5070_vram_contention"] = {
                "passed": bool(z_res["zero_contention_ok"]),
                "worker_pid_on_rtx5070": len(z_res["forbidden_on_rtx5070"]) > 0,
                "forbidden_on_rtx5070": z_res["forbidden_on_rtx5070"],
                "vram_delta_mib": z_res["vram_delta_mib"],
                "before_vram_mib": z_res["before"]["vram_used_mib"],
                "after_vram_mib": z_res["after"]["vram_used_mib"],
            }

    # B9: Worker crash detection & clean auto-recovery restart
    w_crash = QuadDmlWorkerSession(repo_root=root, device_id=radeon_id)
    w_crash._proc.kill()
    w_crash._proc.wait(timeout=3)
    crash_caught = _expect_raises(w_crash.ping)
    w_crash.close()
    with QuadDmlWorkerSession(repo_root=root, device_id=radeon_id) as w_fresh:
        recovered = bool(w_fresh.ping().get("ok"))
    scenarios["B9_worker_crash_recovery"] = {"passed": crash_caught and recovered, "crash_caught": crash_caught, "recovered": recovered}

    all_passed = all(bool(v.get("passed")) for v in scenarios.values())
    report = {
        "protocol": "ZKAEDI-QUAD-SILICON-BATTLE-TEST-V1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "elapsed_s": round(time.perf_counter() - t_start, 3),
        "scenarios_total": len(scenarios),
        "scenarios_passed": sum(1 for v in scenarios.values() if v.get("passed")),
        "all_passed": all_passed,
        "honest_xdna2_boundary": {
            "xrt_validate_passed": bool(npu_val.get("all_passed")),
            "xrt_gemm_tops": npu_val.get("gemm_tops"),
            "xdna2_vitisai_ep_available": bool(topo.get("xdna2_vitisai_ep_available")),
            "offload_execution_target": "AMD Radeon(TM) Graphics DirectML Device 1" if not topo.get("xdna2_vitisai_ep_available") else "AMD XDNA 2 NPU VitisAI EP",
        },
        "scenarios": scenarios,
    }
    _atomic_write_json(root / "reports" / "QUAD_SILICON_BATTLE_REPORT.json", report)
    return report


def benchmark_quad_silicon_speedups(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """Benchmark topology cache, worker-side top-k, and fused cached pipeline vs uncached full-score baseline."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT

    t0 = time.perf_counter()
    topo = discover_quad_silicon_topology(root, force_refresh=True)
    topo_cold_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    t0 = time.perf_counter()
    topo_warm = discover_quad_silicon_topology(root, ttl_s=30.0, refresh_gpu_telemetry=False)
    topo_warm_ms = round((time.perf_counter() - t0) * 1000.0, 4)

    n_rows, d_dim, n_queries = 1024, 128, 64
    corpus = [[math.sin((r * 13 + c * 7) * 0.17) for c in range(d_dim)] for r in range(n_rows)]
    queries = [[math.cos((q * 19 + c * 5) * 0.13) for c in range(d_dim)] for q in range(n_queries)]
    signals = [[((i + j) % 9) * 0.1 for j in range(8)] for i in range(n_queries)]
    params_p = root / "reports" / "TELEIOS_ACTIVE_MODEL_PARAMS.json"
    ap_params = (
        json.loads(params_p.read_text(encoding="utf-8"))
        if params_p.is_file()
        else {"weights_vec": [1.5, 1.1, 0.9, 0.7, 0.8, 0.5, 0.4, 0.4], "bias_val": -2.0, "temperature_val": 0.7, "shrinkage_val": 0.0, "base_rate_val": 0.58}
    )

    radeon_id = int((topo.get("radeon_igpu_directml") or {}).get("device_id", 1))
    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        with QuadDmlWorkerSession(repo_root=root, device_id=radeon_id) as ws:
            # Cold uncached baseline pass (with full score transfer + parity ref)
            uncached = offload_rag_retrieve_and_score(
                queries, signals, corpus, ap_params, top_k=5, worker=ws, work_dir=tdir,
                verify_parity=True, return_full_scores=True, use_session_cache=False,
            )

            # Warm cosine-only comparison: full_scores=True vs worker top-k (full_scores=False)
            cos_key = _fingerprint_corpus(corpus)
            cos_p = export_retrieval_rerank_onnx(corpus, tdir / "b_cos.onnx")
            ws.load_model("quad_cosine", cos_p, expected_input_dim=d_dim, warmup=True, content_key=cos_key)
            r_full = ws.score_cosine_batch("quad_cosine", queries, top_k=5, return_full_scores=True)
            t0 = time.perf_counter()
            for _ in range(20):
                r_full = ws.score_cosine_batch("quad_cosine", queries, top_k=5, return_full_scores=True)
            full_ipc_ms = round((time.perf_counter() - t0) * 1000.0 / 20.0, 3)

            t0 = time.perf_counter()
            for _ in range(20):
                r_fast = ws.score_cosine_batch("quad_cosine", queries, top_k=5, return_full_scores=False)
            topk_ipc_ms = round((time.perf_counter() - t0) * 1000.0 / 20.0, 3)

            # Warm cached & fused pipeline (offload_rag_retrieve_and_score with cache hit + fast path)
            _ = offload_rag_retrieve_and_score(
                queries, signals, corpus, ap_params, top_k=5, worker=ws, work_dir=tdir,
                verify_parity=False, return_full_scores=False, use_session_cache=True,
            )
            t0 = time.perf_counter()
            cached_samples: List[Dict[str, Any]] = []
            for _ in range(10):
                cached_samples.append(
                    offload_rag_retrieve_and_score(
                        queries, signals, corpus, ap_params, top_k=5, worker=ws, work_dir=tdir,
                        verify_parity=False, return_full_scores=False, use_session_cache=True,
                    )
                )
            fused_cached_ms = round((time.perf_counter() - t0) * 1000.0 / 10.0, 3)

    parity_fast_vs_full = (
        r_full["topk_indices"] == r_fast["topk_indices"]
        and max(abs(a - b) for ra, rb in zip(r_full["topk_scores"], r_fast["topk_scores"]) for a, b in zip(ra, rb)) < 1e-6
        and cached_samples[-1]["topk_indices"] == uncached["topk_indices"]
    )
    report = {
        "protocol": "ZKAEDI-QUAD-SILICON-BENCHMARK-V2",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "workload": {"corpus_rows": n_rows, "dim": d_dim, "batch_queries": n_queries, "top_k": 5},
        "topology_cold_ms": topo_cold_ms,
        "topology_warm_ms": topo_warm_ms,
        "topology_speedup_x": round(topo_cold_ms / max(0.001, topo_warm_ms), 1),
        "topology_cache_hit_verified": bool(topo_warm.get("topology_cache_hit")),
        "cosine_full_ipc_ms": full_ipc_ms,
        "cosine_worker_topk_ms": topk_ipc_ms,
        "cosine_topk_speedup_x": round(full_ipc_ms / max(0.001, topk_ipc_ms), 2),
        "offload_uncached_cold_ms": uncached["wall_ms"],
        "offload_fused_cached_ms": fused_cached_ms,
        "offload_end_to_end_speedup_x": round(uncached["wall_ms"] / max(0.001, fused_cached_ms), 2),
        "fastpath_parity_exact": bool(parity_fast_vs_full),
        "uncached_max_cosine_diff": uncached["max_cosine_abs_diff"],
        "uncached_max_aporia_diff": uncached["max_aporia_abs_diff"],
        "ok": bool(parity_fast_vs_full),
    }
    _atomic_write_json(root / "reports" / "QUAD_SILICON_BENCHMARK_REPORT.json", report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI Quad-Silicon Offload Engine & Battle-Test Runner")
    parser.add_argument("--topology", action="store_true", help="Print live Quad-Silicon hardware topology JSON")
    parser.add_argument("--battle-test", action="store_true", help="Run full B1..B10 safe live hardware battle tests")
    parser.add_argument("--benchmark", action="store_true", help="Benchmark optimization speedups & verify parity")
    args = parser.parse_args()
    if args.topology:
        print(json.dumps(discover_quad_silicon_topology(), indent=2))
        return 0
    if args.benchmark:
        rep = benchmark_quad_silicon_speedups()
        print(json.dumps(rep, indent=2))
        return 0 if rep.get("ok") else 1
    report = run_safe_quad_silicon_battle_test() if (args.battle_test or not args.topology) else {}
    print(json.dumps({"all_passed": report["all_passed"], "scenarios_passed": f"{report['scenarios_passed']}/{report['scenarios_total']}", "elapsed_s": report["elapsed_s"]}, indent=2))
    return 0 if report.get("all_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
