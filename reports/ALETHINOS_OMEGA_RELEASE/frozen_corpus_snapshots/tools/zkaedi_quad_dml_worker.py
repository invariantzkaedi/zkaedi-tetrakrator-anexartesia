#!/usr/bin/env python3
"""Persistent DirectML / VitisAI ONNX worker for ZKAEDI Quad-Silicon execution."""

from __future__ import annotations

import argparse
import base64
from collections import OrderedDict
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import onnxruntime as ort

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from zkaedi_catalyst_dml_worker import query_dxgi_adapter_name  # noqa: E402


_MAX_LOADED_MODELS = 32

_WIRE_DTYPES: Dict[str, np.dtype] = {
    "float32": np.dtype("<f4"),
    "float64": np.dtype("<f8"),
    "float16": np.dtype("<f2"),
    "int64": np.dtype("<i8"),
    "int32": np.dtype("<i4"),
    "int16": np.dtype("<i2"),
    "int8": np.dtype("<i1"),
    "uint8": np.dtype("<u1"),
    "bool": np.dtype("?"),
}

_ORT_INPUT_TYPE_TO_DTYPE: Dict[str, np.dtype] = {
    "tensor(float)": np.dtype(np.float32),
    "tensor(double)": np.dtype(np.float64),
    "tensor(float16)": np.dtype(np.float16),
    "tensor(int64)": np.dtype(np.int64),
    "tensor(int32)": np.dtype(np.int32),
    "tensor(int16)": np.dtype(np.int16),
    "tensor(int8)": np.dtype(np.int8),
    "tensor(uint8)": np.dtype(np.uint8),
    "tensor(bool)": np.dtype(np.bool_),
}


def _canonical_dtype_name(dt: Any) -> str:
    name = np.dtype(dt).name
    if name not in _WIRE_DTYPES:
        raise ValueError(f"Unsupported tensor dtype: {dt!r}")
    return name


def _encode_array(arr: np.ndarray) -> Dict[str, Any]:
    arr_np = np.asarray(arr)
    dt_name = _canonical_dtype_name(arr_np.dtype)
    c_arr = np.ascontiguousarray(arr_np, dtype=_WIRE_DTYPES[dt_name])
    if np.issubdtype(c_arr.dtype, np.floating) and not np.all(np.isfinite(c_arr)):
        raise ValueError("Output tensor contains NaN or Inf (rejected fail-closed)")
    return {
        "shape": list(c_arr.shape),
        "dtype": dt_name,
        "b64": base64.b64encode(c_arr.tobytes()).decode("ascii"),
    }


_MAX_SHAPE_ELEMENTS = 16_777_216
_MAX_B64_CHARS = 96_000_000


def _decode_array(spec: Dict[str, Any]) -> np.ndarray:
    if not isinstance(spec, dict):
        raise ValueError("Tensor spec must be a JSON object")
    raw_dtype = spec.get("dtype", "float32")
    if not isinstance(raw_dtype, str) or raw_dtype not in _WIRE_DTYPES:
        raise ValueError(f"Unsupported tensor dtype: {raw_dtype!r}")
    wire_dt = _WIRE_DTYPES[raw_dtype]

    shape_raw = spec.get("shape")
    if (
        not isinstance(shape_raw, list)
        or not shape_raw
        or len(shape_raw) > 4
        or any(isinstance(d, bool) or not isinstance(d, int) or d <= 0 for d in shape_raw)
    ):
        raise ValueError(f"Invalid tensor shape: {shape_raw!r}")
    expected = 1
    for d in shape_raw:
        expected *= int(d)
        if expected > _MAX_SHAPE_ELEMENTS:
            raise ValueError(f"Tensor shape {shape_raw!r} exceeds maximum element budget {_MAX_SHAPE_ELEMENTS}")
    b64 = spec.get("b64")
    if not isinstance(b64, str) or not b64 or len(b64) > _MAX_B64_CHARS:
        raise ValueError("Tensor payload must contain bounded non-empty base64 'b64'")
    raw = base64.b64decode(b64.encode("ascii"), validate=True)
    if (len(raw) % wire_dt.itemsize) != 0:
        raise ValueError(f"{raw_dtype} byte payload length {len(raw)} is not a multiple of {wire_dt.itemsize}")
    arr = np.frombuffer(raw, dtype=wire_dt)
    if arr.size != expected:
        raise ValueError(f"Tensor size mismatch: got {arr.size} elements, expected {expected} for shape {shape_raw}")
    reshaped = np.ascontiguousarray(arr.reshape(tuple(int(d) for d in shape_raw)), dtype=np.dtype(raw_dtype))
    if np.issubdtype(reshaped.dtype, np.floating) and not np.all(np.isfinite(reshaped)):
        raise ValueError("Input tensor contains NaN or Inf (rejected fail-closed)")
    return reshaped


def _resolve_providers(provider_mode: str, device_id: int) -> List[Any]:
    avail = ort.get_available_providers()
    mode = provider_mode.lower().strip()
    if mode == "vitisai":
        if "VitisAIExecutionProvider" not in avail:
            raise RuntimeError(f"VitisAIExecutionProvider requested but unavailable; available={avail}")
        return ["VitisAIExecutionProvider", "CPUExecutionProvider"]
    if mode == "dml":
        if "DmlExecutionProvider" not in avail:
            raise RuntimeError(f"DmlExecutionProvider requested but unavailable; available={avail}")
        return [("DmlExecutionProvider", {"device_id": device_id}), "CPUExecutionProvider"]
    if mode == "cpu":
        return ["CPUExecutionProvider"]
    if mode == "auto":
        if "VitisAIExecutionProvider" in avail:
            return ["VitisAIExecutionProvider", ("DmlExecutionProvider", {"device_id": device_id}), "CPUExecutionProvider"]
        if "DmlExecutionProvider" in avail:
            return [("DmlExecutionProvider", {"device_id": device_id}), "CPUExecutionProvider"]
        raise RuntimeError(f"No accelerated ONNX provider available for auto mode; available={avail}")
    raise ValueError(f"Unsupported provider mode: {provider_mode!r}")


def _emit(obj: Dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(obj, separators=(",", ":"), ensure_ascii=True) + "\n")
    sys.stdout.flush()


def _compute_topk_np(scores: np.ndarray, top_k: int) -> Tuple[List[List[int]], List[List[float]]]:
    """Compute exact descending top-k indices/scores with ascending-index tie breaking."""
    if scores.ndim != 2:
        raise ValueError(f"top_k requires 2D scores tensor, got shape={list(scores.shape)}")
    if np.issubdtype(scores.dtype, np.bool_):
        raise ValueError("top_k requires numeric scores tensor, got bool")
    if np.issubdtype(scores.dtype, np.unsignedinteger):
        scores = scores.astype(np.int64)
    _nrows, ncols = scores.shape
    k_eff = min(int(top_k), int(ncols))
    if k_eff <= 0:
        return [[] for _ in range(_nrows)], [[] for _ in range(_nrows)]
    topk_idx: List[List[int]] = []
    topk_vals: List[List[float]] = []
    for row in scores:
        if k_eff >= ncols:
            order = np.lexsort((np.arange(ncols, dtype=np.int64), -row))[:k_eff]
        else:
            part = np.argpartition(-row, k_eff - 1)[:k_eff]
            cutoff = row[part].min()
            ge_count = int(np.sum(row > cutoff))
            if int(np.sum(row == cutoff)) > 1 and (ge_count + int(np.sum(row == cutoff))) > k_eff:
                cand = np.flatnonzero(row >= cutoff)
            else:
                cand = part
            sub_order = np.lexsort((cand, -row[cand]))[:k_eff]
            order = cand[sub_order]
        topk_idx.append([int(i) for i in order.tolist()])
        topk_vals.append([float(v) for v in row[order].tolist()])
    return topk_idx, topk_vals


def _execute_single_step(
    sessions: "OrderedDict[str, ort.InferenceSession]",
    step_req: Dict[str, Any],
) -> Dict[str, Any]:
    if not isinstance(step_req, dict):
        raise ValueError("Execution step must be a JSON object")
    raw_mid = step_req.get("model_id")
    if not isinstance(raw_mid, str) or not raw_mid.strip():
        raise KeyError(f"Model not loaded: {raw_mid!r}")
    model_id = raw_mid.strip()
    if model_id not in sessions:
        raise KeyError(f"Model not loaded: {model_id!r}")
    sessions.move_to_end(model_id)
    sess = sessions[model_id]

    raw_inputs = step_req.get("inputs") or {}
    if not isinstance(raw_inputs, dict) or not raw_inputs:
        raise ValueError("run requires non-empty 'inputs' mapping")
    feed = {k: _decode_array(v) for k, v in raw_inputs.items()}

    raw_topk = step_req.get("top_k")
    if raw_topk is not None:
        if isinstance(raw_topk, bool) or not isinstance(raw_topk, int) or raw_topk <= 0:
            raise ValueError(f"top_k must be a positive int (not bool), got {raw_topk!r}")
    ret_full = step_req.get("return_full_scores", True)
    if not isinstance(ret_full, bool):
        raise ValueError(f"return_full_scores must be a bool, got {ret_full!r}")

    t0 = time.perf_counter()
    outs = sess.run(None, feed)
    dt_ms = round((time.perf_counter() - t0) * 1000.0, 4)

    out_names = [o.name for o in sess.get_outputs()]
    typed_outs: List[Tuple[str, str, np.ndarray]] = []
    for name, arr in zip(out_names, outs):
        arr_np = np.asarray(arr)
        dt_name = _canonical_dtype_name(arr_np.dtype)
        c_arr = np.ascontiguousarray(arr_np, dtype=_WIRE_DTYPES[dt_name])
        if np.issubdtype(c_arr.dtype, np.floating) and not np.all(np.isfinite(c_arr)):
            raise ValueError(f"Output tensor {name!r} contains NaN or Inf (rejected fail-closed)")
        typed_outs.append((name, dt_name, c_arr))

    encoded_outs: Dict[str, Any] = {}
    topk_indices: Optional[List[List[int]]] = None
    topk_scores: Optional[List[List[float]]] = None
    for name, dt_name, c_arr in typed_outs:
        if raw_topk is not None and name == "scores":
            topk_indices, topk_scores = _compute_topk_np(c_arr, int(raw_topk))
            if not ret_full:
                continue
        encoded_outs[name] = {
            "shape": list(c_arr.shape),
            "dtype": dt_name,
            "b64": base64.b64encode(c_arr.tobytes()).decode("ascii"),
        }

    res: Dict[str, Any] = {
        "model_id": model_id,
        "kernel_ms": dt_ms,
        "active_providers": sess.get_providers(),
        "outputs": encoded_outs,
    }
    if topk_indices is not None and topk_scores is not None:
        res["topk_indices"] = topk_indices
        res["topk_scores"] = topk_scores
    return res


def _extract_ort_node_placement(prof_path: Path) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    if not prof_path.is_file():
        return counts
    events = json.loads(prof_path.read_text(encoding="utf-8"))
    if isinstance(events, list):
        for ev in events:
            if not isinstance(ev, dict):
                continue
            if ev.get("cat") == "Node":
                args_obj = ev.get("args") or {}
                prov = str(args_obj.get("provider") or "UNKNOWN")
                counts[prov] = counts.get(prov, 0) + 1
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description="Persistent ONNX worker for ZKAEDI Quad-Silicon Engine")
    parser.add_argument("--device-id", type=int, default=1)
    parser.add_argument("--provider", default="dml", choices=("auto", "dml", "vitisai", "cpu"))
    parser.add_argument("--require-vendor-hex", default="0x1002")
    args = parser.parse_args()

    adapter_desc = query_dxgi_adapter_name(args.device_id)
    if args.provider in ("dml", "auto") and args.require_vendor_hex:
        expected_v = args.require_vendor_hex.lower()
        if f"vendor={expected_v}" not in adapter_desc.lower():
            raise RuntimeError(
                f"DXGI adapter mismatch on device_id={args.device_id}: expected {expected_v}, got {adapter_desc!r}"
            )

    observed_adapter = "Zen 5 CPU (CPUExecutionProvider)" if args.provider == "cpu" else adapter_desc
    providers_spec = _resolve_providers(args.provider, args.device_id)
    sessions: "OrderedDict[str, ort.InferenceSession]" = OrderedDict()

    _emit(
        {
            "ok": True,
            "event": "ready",
            "device_id": args.device_id,
            "adapter": observed_adapter,
            "observed_provider_mode": args.provider,
            "observed_device_id": args.device_id,
            "observed_adapter": observed_adapter,
            "available_providers": ort.get_available_providers(),
        }
    )

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            if not isinstance(req, dict):
                raise ValueError(f"RPC frame must be a JSON object, got {type(req).__name__}")
            raw_op = req.get("op")
            if not isinstance(raw_op, str) or not raw_op.strip():
                raise ValueError(f"RPC 'op' must be a non-empty string, got {raw_op!r}")
            op = raw_op.strip().lower()
            if op == "ping":
                _emit(
                    {
                        "ok": True,
                        "op": "ping",
                        "device_id": args.device_id,
                        "adapter": observed_adapter,
                        "observed_provider_mode": args.provider,
                        "observed_device_id": args.device_id,
                        "observed_adapter": observed_adapter,
                        "loaded_models": sorted(sessions.keys()),
                        "available_providers": ort.get_available_providers(),
                    }
                )
            elif op == "load":
                raw_mid = req.get("model_id")
                if not isinstance(raw_mid, str) or not raw_mid.strip() or len(raw_mid.strip()) > 128:
                    raise ValueError("load requires non-empty string model_id (<= 128 chars)")
                model_id = raw_mid.strip()
                raw_strict = req.get("strict_native", False)
                if not isinstance(raw_strict, bool):
                    raise ValueError(f"strict_native must be a bool, got {raw_strict!r}")
                onnx_path = Path(str(req.get("onnx_path") or "")).resolve()
                if not onnx_path.is_file():
                    raise FileNotFoundError(f"ONNX model not found: {onnx_path}")
                opts = ort.SessionOptions()
                opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                load_providers = list(providers_spec)
                if raw_strict:
                    opts.add_session_config_entry("session.disable_cpu_ep_fallback", "1")
                    if args.provider == "dml":
                        load_providers = [("DmlExecutionProvider", {"device_id": args.device_id})]
                    elif args.provider == "vitisai":
                        load_providers = ["VitisAIExecutionProvider"]
                sess = ort.InferenceSession(str(onnx_path), opts, providers=load_providers)
                active = sess.get_providers()
                if args.provider == "dml" and "DmlExecutionProvider" not in active:
                    raise RuntimeError(f"DirectML fallback detected: active={active}")
                if args.provider == "vitisai" and "VitisAIExecutionProvider" not in active:
                    raise RuntimeError(f"VitisAI fallback detected: active={active}")
                evicted_ids: List[str] = []
                if model_id in sessions:
                    sessions[model_id] = sess
                    sessions.move_to_end(model_id)
                else:
                    while len(sessions) >= _MAX_LOADED_MODELS:
                        old_id, _old_sess = sessions.popitem(last=False)
                        evicted_ids.append(old_id)
                    sessions[model_id] = sess
                raw_warmup = req.get("warmup", False)
                if not isinstance(raw_warmup, bool):
                    raise ValueError(f"warmup must be a bool, got {raw_warmup!r}")
                warmup_ms = 0.0
                if raw_warmup:
                    w_feed = {}
                    for inp in sess.get_inputs():
                        shape = [1 if (d is None or isinstance(d, str) or int(d) <= 0) else int(d) for d in inp.shape]
                        inp_dt = _ORT_INPUT_TYPE_TO_DTYPE.get(str(inp.type), np.dtype(np.float32))
                        if np.issubdtype(inp_dt, np.floating):
                            w_feed[inp.name] = np.full(tuple(shape), 0.5, dtype=inp_dt)
                        elif np.issubdtype(inp_dt, np.bool_):
                            w_feed[inp.name] = np.full(tuple(shape), True, dtype=inp_dt)
                        else:
                            w_feed[inp.name] = np.full(tuple(shape), 1, dtype=inp_dt)
                    tw0 = time.perf_counter()
                    w_outs = sess.run(None, w_feed)
                    warmup_ms = round((time.perf_counter() - tw0) * 1000.0, 4)
                    for o_meta, o_arr in zip(sess.get_outputs(), w_outs):
                        o_np = np.asarray(o_arr)
                        if np.issubdtype(o_np.dtype, np.floating) and not np.all(np.isfinite(o_np)):
                            raise ValueError(f"Warmup output tensor {o_meta.name!r} contains NaN or Inf")

                _emit(
                    {
                        "ok": True,
                        "op": "load",
                        "model_id": model_id,
                        "loaded_count": len(sessions),
                        "evicted_model_ids": evicted_ids,
                        "warmup_ms": warmup_ms,
                        "strict_native": raw_strict,
                        "fallback_possible": (not raw_strict) and ("CPUExecutionProvider" in active) and (args.provider != "cpu"),
                        "active_providers": active,
                        "inputs": [i.name for i in sess.get_inputs()],
                        "outputs": [o.name for o in sess.get_outputs()],
                    }
                )
            elif op == "unload":
                raw_mid = req.get("model_id")
                if not isinstance(raw_mid, str) or not raw_mid.strip():
                    raise ValueError("unload requires non-empty string model_id")
                model_id = raw_mid.strip()
                existed = sessions.pop(model_id, None) is not None
                _emit({"ok": True, "op": "unload", "model_id": model_id, "evicted": existed, "loaded_count": len(sessions)})
            elif op == "profile_run":
                onnx_path = Path(str(req.get("onnx_path") or "")).resolve()
                if not onnx_path.is_file():
                    raise FileNotFoundError(f"ONNX model not found: {onnx_path}")
                raw_strict = bool(req.get("strict_native", False))
                raw_inputs = req.get("inputs") or {}
                feed = {k: _decode_array(v) for k, v in raw_inputs.items()}
                with tempfile.TemporaryDirectory(prefix="zkaedi_ort_prof_") as td:
                    opts = ort.SessionOptions()
                    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                    opts.enable_profiling = True
                    opts.profile_file_prefix = str(Path(td) / "ort_prof")
                    load_providers = list(providers_spec)
                    if raw_strict:
                        opts.add_session_config_entry("session.disable_cpu_ep_fallback", "1")
                        if args.provider == "dml":
                            load_providers = [("DmlExecutionProvider", {"device_id": args.device_id})]
                        elif args.provider == "vitisai":
                            load_providers = ["VitisAIExecutionProvider"]
                    psess = ort.InferenceSession(str(onnx_path), opts, providers=load_providers)
                    psess.run(None, feed)
                    prof_file = Path(psess.end_profiling())
                    node_counts = _extract_ort_node_placement(prof_file)
                    _emit(
                        {
                            "ok": True,
                            "op": "profile_run",
                            "observed_provider_mode": args.provider,
                            "observed_device_id": args.device_id,
                            "observed_adapter": observed_adapter,
                            "strict_native": raw_strict,
                            "active_providers": psess.get_providers(),
                            "node_provider_counts": node_counts,
                        }
                    )
            elif op == "run":
                step_out = _execute_single_step(sessions, req)
                _emit(
                    {
                        "ok": True,
                        "op": "run",
                        "observed_provider_mode": args.provider,
                        "observed_device_id": args.device_id,
                        "observed_adapter": observed_adapter,
                        **step_out,
                    }
                )
            elif op == "run_pipeline":
                raw_steps = req.get("steps")
                if not isinstance(raw_steps, list) or not raw_steps or len(raw_steps) > 8:
                    raise ValueError("run_pipeline requires 1..8 step objects in 'steps'")
                step_results = [_execute_single_step(sessions, st) for st in raw_steps]
                total_kms = round(sum(float(s["kernel_ms"]) for s in step_results), 4)
                _emit(
                    {
                        "ok": True,
                        "op": "run_pipeline",
                        "observed_provider_mode": args.provider,
                        "observed_device_id": args.device_id,
                        "observed_adapter": observed_adapter,
                        "steps": step_results,
                        "total_kernel_ms": total_kms,
                    }
                )
            elif op == "shutdown":
                _emit({"ok": True, "op": "shutdown"})
                return 0
            else:
                raise ValueError(f"Unknown worker op: {op!r}")
        except Exception as exc:  # noqa: BLE001 — fail-closed JSON-RPC boundary keeps worker alive on hostile frames
            _emit({"ok": False, "error": f"{type(exc).__name__}: {exc}"})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
