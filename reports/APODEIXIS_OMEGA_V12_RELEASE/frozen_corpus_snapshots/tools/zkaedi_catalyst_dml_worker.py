#!/usr/bin/env python3
"""Windows DirectML worker for the [Mo2Fe6S8C] 3D catalyst potential ONNX graph."""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort

BOX_MIN = -6.0
BOX_MAX = 6.0


def query_dxgi_adapter_name(device_id: int) -> str:
    """Query the exact Windows DXGI adapter description for device_id (Rule AV-1)."""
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
        hr = dxgi.CreateDXGIFactory1(ctypes.byref(iid), ctypes.byref(factory))
        if hr != 0:
            return f"DirectML Device {device_id}"
        vtbl = ctypes.cast(
            ctypes.cast(factory, ctypes.POINTER(ctypes.c_void_p))[0],
            ctypes.POINTER(ctypes.c_void_p),
        )
        enum_fn = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, wt.UINT, ctypes.POINTER(ctypes.c_void_p)
        )(vtbl[12])
        release_fn = ctypes.WINFUNCTYPE(wt.ULONG, ctypes.c_void_p)(vtbl[2])
        adapter = ctypes.c_void_p()
        if enum_fn(factory, wt.UINT(device_id), ctypes.byref(adapter)) != 0:
            release_fn(factory)
            return f"DirectML Device {device_id}"
        avtbl = ctypes.cast(
            ctypes.cast(adapter, ctypes.POINTER(ctypes.c_void_p))[0],
            ctypes.POINTER(ctypes.c_void_p),
        )
        desc_fn = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(DXGI_ADAPTER_DESC1)
        )(avtbl[10])
        arelease_fn = ctypes.WINFUNCTYPE(wt.ULONG, ctypes.c_void_p)(avtbl[2])
        desc = DXGI_ADAPTER_DESC1()
        res = desc_fn(adapter, ctypes.byref(desc))
        arelease_fn(adapter)
        release_fn(factory)
        if res == 0:
            return f"{desc.Description} (DirectML Device {device_id}, Vendor=0x{desc.VendorId:04x})"
    except OSError as exc:
        return f"DirectML Device {device_id} (DXGI query unavailable: {exc})"
    return f"DirectML Device {device_id}"


def main() -> int:
    parser = argparse.ArgumentParser(description="DirectML worker for [Mo2Fe6S8C] catalyst potential")
    parser.add_argument("--grid-size", type=int, default=64)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--onnx-path", type=Path, required=True)
    parser.add_argument("--device-id", type=int, default=1)
    parser.add_argument("--out-bin", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    args = parser.parse_args()

    if not args.onnx_path.exists():
        raise FileNotFoundError(f"ONNX model not found: {args.onnx_path}")

    sess_opts = ort.SessionOptions()
    sess_opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    session = ort.InferenceSession(
        str(args.onnx_path),
        sess_opts,
        providers=[("DmlExecutionProvider", {"device_id": args.device_id}), "CPUExecutionProvider"],
    )
    active_providers = session.get_providers()
    if "DmlExecutionProvider" not in active_providers:
        raise RuntimeError(
            f"DirectML fallback detected on device_id={args.device_id}: active providers={active_providers}"
        )

    n = args.grid_size
    repeats = args.repeats
    coords = np.linspace(BOX_MIN, BOX_MAX, n, dtype=np.float32)
    z_np, y_np, x_np = np.meshgrid(coords, coords, coords, indexing="ij")
    feed = {
        "X": np.ascontiguousarray(x_np.reshape(1, 1, n, n, n)),
        "Y": np.ascontiguousarray(y_np.reshape(1, 1, n, n, n)),
        "Z": np.ascontiguousarray(z_np.reshape(1, 1, n, n, n)),
    }

    for _ in range(2):
        _ = session.run(None, feed)

    t0 = time.perf_counter()
    out = None
    for _ in range(repeats):
        out = session.run(None, feed)
    t1 = time.perf_counter()

    elapsed = max(t1 - t0, 1e-9)
    total_voxels = n ** 3
    throughput_mvs = (total_voxels * repeats / elapsed) / 1e6

    flat = np.ascontiguousarray(out[0].astype(np.float32, copy=False)).flatten()
    args.out_bin.parent.mkdir(parents=True, exist_ok=True)
    args.out_bin.write_bytes(flat.tobytes())

    adapter_desc = query_dxgi_adapter_name(args.device_id)
    metrics = {
        "platform": adapter_desc,
        "device_id": args.device_id,
        "active_providers": active_providers,
        "throughput_mvs": throughput_mvs,
        "elapsed_seconds": elapsed,
        "min_potential_ev": float(np.min(flat)),
        "max_potential_ev": float(np.max(flat)),
        "mean_potential_ev": float(np.mean(flat)),
        "sha256": hashlib.sha256(flat.tobytes()).hexdigest(),
        "status": "PASS",
    }
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
