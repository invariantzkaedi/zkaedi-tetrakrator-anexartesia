#!/usr/bin/env python3
"""ZKAEDI TETRAKRATOR v10.0 — POLYMORPHIA, ISOPOLITEIA, METRON & KAIROS Economics Engine."""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import math
import statistics
import struct
import subprocess
import sys
import tempfile
import threading
import time
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_henosis_grand import _atomic_write_json  # noqa: E402
from zkaedi_phronesis import TrapezoidalGpuPowerMeter  # noqa: E402
from zkaedi_quad_silicon_engine import (  # noqa: E402
    QuadDmlWorkerSession,
    _decode_tensor,
    _encode_tensor,
    _onnx_attr_int,
    _onnx_attr_ints,
    _onnx_node,
    _onnx_node_attrs,
    _onnx_tensor_typed,
    _onnx_value_info_2d,
    _onnx_value_info_nd,
    _ref_cosine_scores,
    _serialize_onnx_graph,
    acquire_rtx5070_exclusive_lock,
    discover_quad_silicon_topology,
    export_retrieval_rerank_onnx,
    sample_rtx5070_guard_telemetry,
    validate_xdna2_npu_safe,
)
from zkaedi_teleios_wasm_runtime import TeleiosWasmRuntime  # noqa: E402
from zkaedi_tetrakrator_receipts import (  # noqa: E402
    build_signed_compute_receipt,
    load_or_create_tetrakrator_keypair,
    sha256_canonical_json,
)

STATUS_VERIFIED_NATIVE = "VERIFIED_NATIVE"
STATUS_VERIFIED_FALLBACK = "VERIFIED_FALLBACK"
STATUS_NOT_SUPPORTED = "NOT_SUPPORTED"
STATUS_FAILED = "FAILED"
STATUS_NOT_TESTED = "NOT_TESTED"

WIRE_NINE_DTYPES: Tuple[str, ...] = (
    "float16",
    "float32",
    "float64",
    "int8",
    "int16",
    "int32",
    "int64",
    "uint8",
    "bool",
)


def _ulp_diff_f32(a: float, b: float) -> int:
    ia = struct.unpack("<i", struct.pack("<f", float(a)))[0]
    ib = struct.unpack("<i", struct.pack("<f", float(b)))[0]
    if ia < 0:
        ia = 0x80000000 - ia
    if ib < 0:
        ib = 0x80000000 - ib
    return abs(ia - ib)


def _ulp_diff_f64(a: float, b: float) -> int:
    ia = struct.unpack("<q", struct.pack("<d", float(a)))[0]
    ib = struct.unpack("<q", struct.pack("<d", float(b)))[0]
    if ia < 0:
        ia = 0x8000000000000000 - ia
    if ib < 0:
        ib = 0x8000000000000000 - ib
    return abs(ia - ib)


def _compare_outputs(
    dtype: str,
    got: Sequence[Any],
    expected: Sequence[Any],
    *,
    atol: float = 1e-4,
    rtol: float = 1e-3,
) -> Tuple[bool, float, float, int]:
    if len(got) != len(expected):
        return False, float("inf"), float("inf"), (1 << 60)
    if dtype == "bool":
        ok = all(bool(a) is bool(b) for a, b in zip(got, expected))
        return ok, 0.0 if ok else 1.0, 0.0 if ok else 1.0, 0 if ok else 1
    if dtype in ("int8", "int16", "int32", "int64", "uint8"):
        diffs = [abs(int(a) - int(b)) for a, b in zip(got, expected)]
        md = max(diffs) if diffs else 0
        ok = md == 0
        return ok, float(md), (0.0 if ok else 1.0), int(md)

    max_abs = 0.0
    max_rel = 0.0
    max_ulp = 0
    for a_v, b_v in zip(got, expected):
        fa, fb = float(a_v), float(b_v)
        if not (math.isfinite(fa) and math.isfinite(fb)):
            return False, float("inf"), float("inf"), (1 << 60)
        ad = abs(fa - fb)
        rd = ad / max(1e-12, abs(fb))
        max_abs = max(max_abs, ad)
        max_rel = max(max_rel, rd)
        if dtype == "float64":
            max_ulp = max(max_ulp, _ulp_diff_f64(fa, fb))
        else:
            max_ulp = max(max_ulp, _ulp_diff_f32(fa, fb))
    ok = (max_abs <= atol) or (max_rel <= rtol)
    return ok, float(f"{max_abs:.4e}"), float(f"{max_rel:.4e}"), int(max_ulp)


def _build_wire_identity_cases() -> List[Dict[str, Any]]:
    cases: List[Tuple[str, int, List[Any]]] = [
        ("float16", 10, [1.5, -2.25, 0.5, 64.0]),
        ("float32", 1, [1.25, -3.5, 0.125, 42.0]),
        ("float64", 11, [1e100, -1e-100, math.pi, 0.0]),
        ("int8", 3, [-128, -5, 0, 127]),
        ("int16", 5, [-32768, -256, 1024, 32767]),
        ("int32", 6, [-100000, -1, 42, 2000000]),
        ("int64", 7, [16_777_217, 9_007_199_254_740_991, -16_777_219, 0]),
        ("uint8", 2, [0, 1, 128, 255]),
        ("bool", 9, [True, False, True, False]),
    ]
    out: List[Dict[str, Any]] = []
    for dt_name, etype, vals in cases:
        g = _serialize_onnx_graph(
            f"wire_id_{dt_name}",
            nodes=[_onnx_node("Identity", ["x"], ["y"])],
            inits=[],
            inputs=[_onnx_value_info_2d("x", 4, elem_type=etype)],
            outputs=[_onnx_value_info_2d("y", 4, elem_type=etype)],
        )
        out.append(
            {
                "id": f"{dt_name}:Identity",
                "dtype": dt_name,
                "op": "Identity",
                "model_bytes": g,
                "inputs": {"x": _encode_tensor(vals, [1, 4], dt_name)},
                "expected_dtype": dt_name,
                "expected": list(vals),
                "atol": 1e-3 if dt_name == "float16" else 1e-6,
            }
        )
    return out


def _build_operator_matrix_cases() -> List[Dict[str, Any]]:
    """Construct all 23 concrete typed ONNX opset-13 operator contracts across the 9 wire dtypes."""
    cases: List[Dict[str, Any]] = []

    def add_case(dtype: str, op_label: str, graph_bytes: bytes, inputs: Dict[str, Any], exp_dtype: str, expected: List[Any], atol: float = 1e-4) -> None:
        cases.append(
            {
                "id": f"{dtype}:{op_label}",
                "dtype": dtype,
                "op": op_label,
                "model_bytes": graph_bytes,
                "inputs": inputs,
                "expected_dtype": exp_dtype,
                "expected": expected,
                "atol": atol,
            }
        )

    # FP16 (elem_type=10): Add, MatMul, Cast(FP32->FP16)
    add_case(
        "float16",
        "Add",
        _serialize_onnx_graph(
            "f16_add",
            [_onnx_node("Add", ["x", "c"], ["y"])],
            [_onnx_tensor_typed("c", (1, 4), [0.5, 1.0, -2.0, 4.0], elem_type=10)],
            [_onnx_value_info_2d("x", 4, 10)],
            [_onnx_value_info_2d("y", 4, 10)],
        ),
        {"x": _encode_tensor([1.5, 2.0, 3.5, -1.0], [1, 4], "float16")},
        "float16",
        [2.0, 3.0, 1.5, 3.0],
        atol=1e-2,
    )
    add_case(
        "float16",
        "MatMul",
        _serialize_onnx_graph(
            "f16_mm",
            [_onnx_node("MatMul", ["x", "w"], ["y"])],
            [_onnx_tensor_typed("w", (4, 2), [1.0, 0.0, 0.0, 1.0, 2.0, -1.0, 0.5, 0.5], elem_type=10)],
            [_onnx_value_info_2d("x", 4, 10)],
            [_onnx_value_info_2d("y", 2, 10)],
        ),
        {"x": _encode_tensor([2.0, 4.0, 1.0, 2.0], [1, 4], "float16")},
        "float16",
        [5.0, 4.0],
        atol=2e-2,
    )
    add_case(
        "float16",
        "Cast",
        _serialize_onnx_graph(
            "f16_cast",
            [_onnx_node_attrs("Cast", ["x"], ["y"], [_onnx_attr_int("to", 10)])],
            [],
            [_onnx_value_info_2d("x", 4, 1)],
            [_onnx_value_info_2d("y", 4, 10)],
        ),
        {"x": _encode_tensor([1.25, -2.5, 0.5, 8.0], [1, 4], "float32")},
        "float16",
        [1.25, -2.5, 0.5, 8.0],
        atol=1e-2,
    )

    # FP32 (elem_type=1): MatMul, ReduceSum, Softmax
    add_case(
        "float32",
        "MatMul",
        _serialize_onnx_graph(
            "f32_mm",
            [_onnx_node("MatMul", ["x", "w"], ["y"])],
            [_onnx_tensor_typed("w", (4, 2), [1.0, 2.0, 0.5, -1.0, 2.0, 0.0, 0.0, 3.0], elem_type=1)],
            [_onnx_value_info_2d("x", 4, 1)],
            [_onnx_value_info_2d("y", 2, 1)],
        ),
        {"x": _encode_tensor([2.0, 4.0, 1.5, -1.0], [1, 4], "float32")},
        "float32",
        [7.0, -3.0],
        atol=1e-5,
    )
    add_case(
        "float32",
        "ReduceSum",
        _serialize_onnx_graph(
            "f32_rsum",
            [_onnx_node_attrs("ReduceSum", ["x", "axes"], ["y"], [_onnx_attr_int("keepdims", 1)])],
            [_onnx_tensor_typed("axes", (1,), [1], elem_type=7)],
            [_onnx_value_info_2d("x", 4, 1)],
            [_onnx_value_info_2d("y", 1, 1)],
        ),
        {"x": _encode_tensor([1.25, 2.5, -0.75, 3.0], [1, 4], "float32")},
        "float32",
        [6.0],
        atol=1e-5,
    )
    sm_in = [1.0, 2.0, 3.0, 0.0]
    exps = [math.exp(v - 3.0) for v in sm_in]
    sm_exp = [e / sum(exps) for e in exps]
    add_case(
        "float32",
        "Softmax",
        _serialize_onnx_graph(
            "f32_sm",
            [_onnx_node_attrs("Softmax", ["x"], ["y"], [_onnx_attr_int("axis", 1)])],
            [],
            [_onnx_value_info_2d("x", 4, 1)],
            [_onnx_value_info_2d("y", 4, 1)],
        ),
        {"x": _encode_tensor(sm_in, [1, 4], "float32")},
        "float32",
        sm_exp,
        atol=1e-5,
    )

    # FP64 (elem_type=11): Add, MatMul, ReduceSum
    add_case(
        "float64",
        "Add",
        _serialize_onnx_graph(
            "f64_add",
            [_onnx_node("Add", ["x", "c"], ["y"])],
            [_onnx_tensor_typed("c", (1, 4), [1e-12, 2.0, -3.5, 4.25], elem_type=11)],
            [_onnx_value_info_2d("x", 4, 11)],
            [_onnx_value_info_2d("y", 4, 11)],
        ),
        {"x": _encode_tensor([1.0, -2.0, 3.5, 0.75], [1, 4], "float64")},
        "float64",
        [1.0 + 1e-12, 0.0, 0.0, 5.0],
        atol=1e-12,
    )
    add_case(
        "float64",
        "MatMul",
        _serialize_onnx_graph(
            "f64_mm",
            [_onnx_node("MatMul", ["x", "w"], ["y"])],
            [_onnx_tensor_typed("w", (4, 2), [1.0, -1.0, 0.5, 0.5, 2.0, 0.0, -1.0, 3.0], elem_type=11)],
            [_onnx_value_info_2d("x", 4, 11)],
            [_onnx_value_info_2d("y", 2, 11)],
        ),
        {"x": _encode_tensor([3.0, 2.0, 1.0, 4.0], [1, 4], "float64")},
        "float64",
        [2.0, 10.0],
        atol=1e-12,
    )
    add_case(
        "float64",
        "ReduceSum",
        _serialize_onnx_graph(
            "f64_rsum",
            [_onnx_node_attrs("ReduceSum", ["x", "axes"], ["y"], [_onnx_attr_int("keepdims", 1)])],
            [_onnx_tensor_typed("axes", (1,), [1], elem_type=7)],
            [_onnx_value_info_2d("x", 4, 11)],
            [_onnx_value_info_2d("y", 1, 11)],
        ),
        {"x": _encode_tensor([1.5, 2.5, -0.5, 6.5], [1, 4], "float64")},
        "float64",
        [10.0],
        atol=1e-12,
    )

    # INT8 (elem_type=3): Cast, Add, MatMulInteger
    add_case(
        "int8",
        "Cast",
        _serialize_onnx_graph(
            "i8_cast",
            [_onnx_node_attrs("Cast", ["x"], ["y"], [_onnx_attr_int("to", 3)])],
            [],
            [_onnx_value_info_2d("x", 4, 6)],
            [_onnx_value_info_2d("y", 4, 3)],
        ),
        {"x": _encode_tensor([-128, -5, 42, 127], [1, 4], "int32")},
        "int8",
        [-128, -5, 42, 127],
    )
    add_case(
        "int8",
        "Add",
        _serialize_onnx_graph(
            "i8_add",
            [_onnx_node("Add", ["x", "c"], ["y"])],
            [_onnx_tensor_typed("c", (1, 4), [1, -2, 3, -4], elem_type=3)],
            [_onnx_value_info_2d("x", 4, 3)],
            [_onnx_value_info_2d("y", 4, 3)],
        ),
        {"x": _encode_tensor([10, 20, -10, 5], [1, 4], "int8")},
        "int8",
        [11, 18, -7, 1],
    )
    add_case(
        "int8",
        "MatMulInteger",
        _serialize_onnx_graph(
            "i8_mmi",
            [_onnx_node("MatMulInteger", ["a", "b"], ["y"])],
            [_onnx_tensor_typed("b", (4, 2), [1, 2, -1, 0, 3, -2, 4, 1], elem_type=3)],
            [_onnx_value_info_2d("a", 4, 3)],
            [_onnx_value_info_2d("y", 2, 6)],
        ),
        {"a": _encode_tensor([2, -3, 4, 1], [1, 4], "int8")},
        "int32",
        [21, -3],
    )

    # INT16 (elem_type=5): Cast, Add
    add_case(
        "int16",
        "Cast",
        _serialize_onnx_graph(
            "i16_cast",
            [_onnx_node_attrs("Cast", ["x"], ["y"], [_onnx_attr_int("to", 5)])],
            [],
            [_onnx_value_info_2d("x", 4, 6)],
            [_onnx_value_info_2d("y", 4, 5)],
        ),
        {"x": _encode_tensor([-1200, 0, 512, 30000], [1, 4], "int32")},
        "int16",
        [-1200, 0, 512, 30000],
    )
    add_case(
        "int16",
        "Add",
        _serialize_onnx_graph(
            "i16_add",
            [_onnx_node("Add", ["x", "c"], ["y"])],
            [_onnx_tensor_typed("c", (1, 4), [100, -200, 300, -400], elem_type=5)],
            [_onnx_value_info_2d("x", 4, 5)],
            [_onnx_value_info_2d("y", 4, 5)],
        ),
        {"x": _encode_tensor([1000, 2000, -500, 400], [1, 4], "int16")},
        "int16",
        [1100, 1800, -200, 0],
    )

    # INT32 (elem_type=6): Add, Mul, ReduceSum
    add_case(
        "int32",
        "Add",
        _serialize_onnx_graph(
            "i32_add",
            [_onnx_node("Add", ["x", "c"], ["y"])],
            [_onnx_tensor_typed("c", (1, 4), [10, -20, 30, -40], elem_type=6)],
            [_onnx_value_info_2d("x", 4, 6)],
            [_onnx_value_info_2d("y", 4, 6)],
        ),
        {"x": _encode_tensor([100, 200, -30, 50], [1, 4], "int32")},
        "int32",
        [110, 180, 0, 10],
    )
    add_case(
        "int32",
        "Mul",
        _serialize_onnx_graph(
            "i32_mul",
            [_onnx_node("Mul", ["x", "c"], ["y"])],
            [_onnx_tensor_typed("c", (1, 4), [2, -3, 4, 0], elem_type=6)],
            [_onnx_value_info_2d("x", 4, 6)],
            [_onnx_value_info_2d("y", 4, 6)],
        ),
        {"x": _encode_tensor([11, 22, -5, 99], [1, 4], "int32")},
        "int32",
        [22, -66, -20, 0],
    )
    add_case(
        "int32",
        "ReduceSum",
        _serialize_onnx_graph(
            "i32_rsum",
            [_onnx_node_attrs("ReduceSum", ["x", "axes"], ["y"], [_onnx_attr_int("keepdims", 1)])],
            [_onnx_tensor_typed("axes", (1,), [1], elem_type=7)],
            [_onnx_value_info_2d("x", 4, 6)],
            [_onnx_value_info_2d("y", 1, 6)],
        ),
        {"x": _encode_tensor([10, 25, -5, 70], [1, 4], "int32")},
        "int32",
        [100],
    )

    # INT64 (elem_type=7): ArgMax, Gather, Add
    add_case(
        "int64",
        "ArgMax",
        _serialize_onnx_graph(
            "i64_argmax",
            [_onnx_node_attrs("ArgMax", ["x"], ["y"], [_onnx_attr_int("axis", 1), _onnx_attr_int("keepdims", 1)])],
            [],
            [_onnx_value_info_2d("x", 4, 1)],
            [_onnx_value_info_2d("y", 1, 7)],
        ),
        {"x": _encode_tensor([0.1, 0.9, 0.3, -2.0], [1, 4], "float32")},
        "int64",
        [1],
    )
    add_case(
        "int64",
        "Gather",
        _serialize_onnx_graph(
            "i64_gather",
            [_onnx_node_attrs("Gather", ["table", "idx"], ["y"], [_onnx_attr_int("axis", 0)])],
            [_onnx_tensor_typed("table", (3, 2), [16_777_217, 16_777_218, 9_007_199_254_740_991, -42, 7, 8], elem_type=7)],
            [_onnx_value_info_nd("idx", [2], elem_type=7)],
            [_onnx_value_info_nd("y", [2, 2], elem_type=7)],
        ),
        {"idx": _encode_tensor([1, 0], [2], "int64")},
        "int64",
        [9_007_199_254_740_991, -42, 16_777_217, 16_777_218],
    )
    add_case(
        "int64",
        "Add",
        _serialize_onnx_graph(
            "i64_add",
            [_onnx_node("Add", ["x", "c"], ["y"])],
            [_onnx_tensor_typed("c", (1, 4), [1, 2, -3, 100], elem_type=7)],
            [_onnx_value_info_2d("x", 4, 7)],
            [_onnx_value_info_2d("y", 4, 7)],
        ),
        {"x": _encode_tensor([16_777_216, 9_007_199_254_740_989, 3, -100], [1, 4], "int64")},
        "int64",
        [16_777_217, 9_007_199_254_740_991, 0, 0],
    )

    # UINT8 (elem_type=2): Cast, Add
    add_case(
        "uint8",
        "Cast",
        _serialize_onnx_graph(
            "u8_cast",
            [_onnx_node_attrs("Cast", ["x"], ["y"], [_onnx_attr_int("to", 2)])],
            [],
            [_onnx_value_info_2d("x", 4, 6)],
            [_onnx_value_info_2d("y", 4, 2)],
        ),
        {"x": _encode_tensor([0, 7, 128, 255], [1, 4], "int32")},
        "uint8",
        [0, 7, 128, 255],
    )
    add_case(
        "uint8",
        "Add",
        _serialize_onnx_graph(
            "u8_add",
            [_onnx_node("Add", ["x", "c"], ["y"])],
            [_onnx_tensor_typed("c", (1, 4), [1, 2, 3, 5], elem_type=2)],
            [_onnx_value_info_2d("x", 4, 2)],
            [_onnx_value_info_2d("y", 4, 2)],
        ),
        {"x": _encode_tensor([10, 20, 250, 200], [1, 4], "uint8")},
        "uint8",
        [11, 22, 253, 205],
    )

    # BOOL (elem_type=9): And, Or, Not, Where
    add_case(
        "bool",
        "And",
        _serialize_onnx_graph(
            "b_and",
            [_onnx_node("And", ["x", "c"], ["y"])],
            [_onnx_tensor_typed("c", (1, 4), [True, False, True, False], elem_type=9)],
            [_onnx_value_info_2d("x", 4, 9)],
            [_onnx_value_info_2d("y", 4, 9)],
        ),
        {"x": _encode_tensor([True, True, False, False], [1, 4], "bool")},
        "bool",
        [True, False, False, False],
    )
    add_case(
        "bool",
        "Or",
        _serialize_onnx_graph(
            "b_or",
            [_onnx_node("Or", ["x", "c"], ["y"])],
            [_onnx_tensor_typed("c", (1, 4), [True, False, True, False], elem_type=9)],
            [_onnx_value_info_2d("x", 4, 9)],
            [_onnx_value_info_2d("y", 4, 9)],
        ),
        {"x": _encode_tensor([True, True, False, False], [1, 4], "bool")},
        "bool",
        [True, True, True, False],
    )
    add_case(
        "bool",
        "Not",
        _serialize_onnx_graph(
            "b_not",
            [_onnx_node("Not", ["x"], ["y"])],
            [],
            [_onnx_value_info_2d("x", 4, 9)],
            [_onnx_value_info_2d("y", 4, 9)],
        ),
        {"x": _encode_tensor([True, False, True, False], [1, 4], "bool")},
        "bool",
        [False, True, False, True],
    )
    add_case(
        "bool",
        "Where",
        _serialize_onnx_graph(
            "b_where",
            [_onnx_node("Where", ["cond", "xt", "xf"], ["y"])],
            [
                _onnx_tensor_typed("xt", (1, 4), [10.0, 20.0, 30.0, 40.0], elem_type=1),
                _onnx_tensor_typed("xf", (1, 4), [-1.0, -2.0, -3.0, -4.0], elem_type=1),
            ],
            [_onnx_value_info_2d("cond", 4, 9)],
            [_onnx_value_info_2d("y", 4, 1)],
        ),
        {"cond": _encode_tensor([True, False, True, False], [1, 4], "bool")},
        "float32",
        [10.0, -2.0, 30.0, -4.0],
        atol=1e-5,
    )
    return cases


def _probe_case_on_session(
    ws: QuadDmlWorkerSession,
    tmp_dir: Path,
    case: Dict[str, Any],
    *,
    is_cpu_backend: bool,
) -> Dict[str, Any]:
    cid = str(case["id"])
    safe_tag = cid.replace(":", "_")
    onnx_p = tmp_dir / f"{safe_tag}.onnx"
    onnx_p.write_bytes(case["model_bytes"])

    def _exec(strict_native: bool) -> Tuple[str, Dict[str, Any]]:
        load_r = ws.load_model(f"m_{safe_tag}_{int(strict_native)}", onnx_p, warmup=True, strict_native=strict_native)
        t0 = time.perf_counter()
        run_r = ws.run_raw(f"m_{safe_tag}_{int(strict_native)}", case["inputs"])
        wall_ms = round((time.perf_counter() - t0) * 1000.0, 4)
        out_spec = run_r["outputs"]["y"]
        _sh, got_dt, got_vals = _decode_tensor(out_spec)
        if got_dt != case["expected_dtype"]:
            return STATUS_FAILED, {"reason": f"dtype_mismatch:{got_dt}!={case['expected_dtype']}", "wall_ms": wall_ms}
        ok, max_abs, max_rel, max_ulp = _compare_outputs(got_dt, got_vals, case["expected"], atol=float(case.get("atol", 1e-4)))
        if not ok:
            return STATUS_FAILED, {
                "reason": "numerical_mismatch",
                "got": got_vals,
                "expected": case["expected"],
                "max_abs_diff": max_abs,
                "max_rel_diff": max_rel,
                "max_ulp_diff": max_ulp,
                "wall_ms": wall_ms,
            }
        status = STATUS_VERIFIED_NATIVE if (is_cpu_backend or strict_native) else STATUS_VERIFIED_FALLBACK
        return status, {
            "status": status,
            "strict_native_loaded": bool(load_r.get("strict_native")),
            "fallback_possible": bool(load_r.get("fallback_possible")),
            "active_providers": run_r.get("active_providers"),
            "kernel_ms": float(run_r.get("kernel_ms", 0.0)),
            "wall_ms": wall_ms,
            "max_abs_diff": max_abs,
            "max_rel_diff": max_rel,
            "max_ulp_diff": max_ulp,
        }

    if is_cpu_backend:
        try:
            st, info = _exec(False)
            return {"status": st, **info}
        except (RuntimeError, ValueError, OSError) as exc:
            return {"status": STATUS_NOT_SUPPORTED, "error": str(exc)[:220]}

    # Accelerator backend: test strict_native=True FIRST so CPU fallback is NEVER mislabeled native
    try:
        st, info = _exec(True)
        return {"status": st, **info}
    except (RuntimeError, ValueError, OSError) as native_exc:
        try:
            st_fb, info_fb = _exec(False)
            return {
                "status": st_fb,
                "native_error": str(native_exc)[:180],
                **info_fb,
            }
        except (RuntimeError, ValueError, OSError) as fb_exc:
            return {
                "status": STATUS_NOT_SUPPORTED,
                "native_error": str(native_exc)[:180],
                "fallback_error": str(fb_exc)[:180],
            }


def run_polymorphia_operator_matrix(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """Run 9-dtype wire round-trip + 26-op capability matrix across CPU, Radeon DML, RTX 5070 DML & XDNA 2."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    t0 = time.perf_counter()
    topo = discover_quad_silicon_topology(root)
    radeon_id = int((topo.get("radeon_igpu_directml") or {}).get("device_id", 1))
    dxgi_list = (topo.get("radeon_igpu_directml") or {}).get("dxgi_adapters") or []
    rtx_dml_id = next((i for i, d in enumerate(dxgi_list) if "vendor=0x10de" in str(d).lower()), 0)

    wire_cases = _build_wire_identity_cases()
    op_cases = _build_operator_matrix_cases()
    all_cases = wire_cases + op_cases

    matrix: Dict[str, Dict[str, Any]] = {}
    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        # 1. Zen 5 CPU ONNX EP
        cpu_res: Dict[str, Any] = {}
        with QuadDmlWorkerSession(repo_root=root, provider="cpu", require_vendor_hex="") as cpu_ws:
            for c in all_cases:
                cpu_res[c["id"]] = _probe_case_on_session(cpu_ws, tdir, c, is_cpu_backend=True)
        matrix["zen5_cpu_ort"] = cpu_res

        # 2. AMD Radeon DirectML
        rad_res: Dict[str, Any] = {}
        with QuadDmlWorkerSession(repo_root=root, device_id=radeon_id, provider="dml", require_vendor_hex="0x1002") as rad_ws:
            for c in all_cases:
                rad_res[c["id"]] = _probe_case_on_session(rad_ws, tdir, c, is_cpu_backend=False)
        matrix["radeon_dml1"] = rad_res

        # 3. NVIDIA RTX 5070 DirectML (strictly sequential under lock!)
        rtx_res: Dict[str, Any] = {}
        with acquire_rtx5070_exclusive_lock(timeout_s=10.0):
            with QuadDmlWorkerSession(repo_root=root, device_id=rtx_dml_id, provider="dml", require_vendor_hex="0x10de") as rtx_ws:
                for c in all_cases:
                    rtx_res[c["id"]] = _probe_case_on_session(rtx_ws, tdir, c, is_cpu_backend=False)
        matrix["rtx5070_dml0"] = rtx_res

        # 4. AMD XDNA 2 NPU — honest NOT_SUPPORTED for ONNX (VitisAI EP absent) + physical xrt-smi check
        npu_vitis = bool(topo.get("xdna2_vitisai_ep_available"))
        npu_res: Dict[str, Any] = {}
        for c in all_cases:
            npu_res[c["id"]] = {
                "status": STATUS_NOT_SUPPORTED if not npu_vitis else STATUS_NOT_TESTED,
                "reason": "VitisAIExecutionProvider unavailable in .venv-dml ONNX runtime; physical NPU verified separately via xrt-smi",
            }
        matrix["xdna2_npu_vitisai"] = npu_res

    xdna2_val = validate_xdna2_npu_safe(("latency", "gemm"))

    def _summarize(bk: str) -> Dict[str, int]:
        counts = {
            STATUS_VERIFIED_NATIVE: 0,
            STATUS_VERIFIED_FALLBACK: 0,
            STATUS_NOT_SUPPORTED: 0,
            STATUS_FAILED: 0,
            STATUS_NOT_TESTED: 0,
        }
        for cell in matrix[bk].values():
            st = str(cell.get("status", STATUS_NOT_TESTED))
            counts[st] = counts.get(st, 0) + 1
        return counts

    summaries = {bk: _summarize(bk) for bk in matrix}
    wire_9_cpu_ok = all(matrix["zen5_cpu_ort"][w["id"]]["status"] == STATUS_VERIFIED_NATIVE for w in wire_cases)
    no_failures = all(s[STATUS_FAILED] == 0 for s in summaries.values())
    passed = wire_9_cpu_ok and no_failures and bool(xdna2_val.get("all_passed"))

    report = {
        "protocol": "ZKAEDI-TETRAKRATOR-POLYMORPHIA-V10",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "passed": passed,
        "wire_dtypes": list(WIRE_NINE_DTYPES),
        "wire_9_cpu_verified": wire_9_cpu_ok,
        "total_cases_per_backend": len(all_cases),
        "backend_summaries": summaries,
        "physical_xdna2_xrt_validate": xdna2_val,
        "matrix": matrix,
    }
    _atomic_write_json(root / "reports" / "TETRAKRATOR_OPERATOR_COVERAGE_MATRIX.json", report)
    return report


def _pct_summary(samples_ms: Sequence[float]) -> Dict[str, float]:
    s = sorted(float(x) for x in samples_ms)
    if not s:
        return {"p50_ms": 0.0, "p95_ms": 0.0, "p99_ms": 0.0, "mean_ms": 0.0}
    n = len(s)
    return {
        "p50_ms": round(s[min(n - 1, int(0.50 * (n - 1)))], 4),
        "p95_ms": round(s[min(n - 1, int(0.95 * (n - 1)))], 4),
        "p99_ms": round(s[min(n - 1, int(0.99 * (n - 1)))], 4),
        "mean_ms": round(statistics.mean(s), 4),
    }


def _bench_worker_cosine(
    *,
    root: Path,
    provider: str,
    device_id: Optional[int],
    vendor_hex: str,
    onnx_path: Path,
    queries: List[List[float]],
    ref_cos: List[List[float]],
    n_iters: int = 30,
    measure_rtx_energy: bool = False,
) -> Dict[str, Any]:
    t_start = time.perf_counter()
    with QuadDmlWorkerSession(repo_root=root, device_id=device_id, provider=provider, require_vendor_hex=vendor_hex) as ws:
        startup_ms = round((time.perf_counter() - t_start) * 1000.0, 3)

        t_ld0 = time.perf_counter()
        ld_cold = ws.load_model("cos_bench", onnx_path, expected_input_dim=len(queries[0]), warmup=True, content_key="bench_k1")
        cold_load_ms = round((time.perf_counter() - t_ld0) * 1000.0, 3)

        t_ldw0 = time.perf_counter()
        _ = ws.load_model("cos_bench", onnx_path, expected_input_dim=len(queries[0]), content_key="bench_k1")
        warm_load_ms = round((time.perf_counter() - t_ldw0) * 1000.0, 4)

        # Warmup 3 iterations
        for _ in range(3):
            ws.score_cosine_batch("cos_bench", queries, top_k=5, return_full_scores=False)

        wall_samples: List[float] = []
        kernel_samples: List[float] = []
        energy_j: Optional[float] = None
        peak_vram_mib: Optional[float] = None
        meter_ctx = TrapezoidalGpuPowerMeter(interval_s=0.10) if measure_rtx_energy else None
        if meter_ctx is not None:
            meter_ctx.__enter__()
        try:
            for _ in range(n_iters):
                tw0 = time.perf_counter()
                r = ws.score_cosine_batch("cos_bench", queries, top_k=5, return_full_scores=False)
                wall_samples.append((time.perf_counter() - tw0) * 1000.0)
                kernel_samples.append(float(r.get("kernel_ms", 0.0)))
            r_parity = ws.score_cosine_batch("cos_bench", queries, top_k=5, return_full_scores=True)
        finally:
            if meter_ctx is not None:
                meter_ctx.__exit__(None, None, None)
                pwr = meter_ctx.summarize()
                energy_j = float(pwr.get("energy_j", 0.0))
                peak_vram_mib = float(pwr.get("peak_vram_mib", 0.0))

        # Separate untimed host RAM measurement so tracemalloc hooks never skew latency
        tracemalloc.start()
        try:
            ws.score_cosine_batch("cos_bench", queries, top_k=5, return_full_scores=False)
            _cur_ram, peak_ram = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()

    max_abs = max(abs(a - b) for row_a, row_b in zip(r_parity["scores"], ref_cos) for a, b in zip(row_a, row_b))
    total_queries = n_iters * len(queries)
    total_s = max(1e-6, sum(wall_samples) / 1000.0)
    wall_stats = _pct_summary(wall_samples)
    kern_stats = _pct_summary(kernel_samples)
    j_per_1k_q = round((energy_j / total_queries) * 1000.0, 3) if energy_j is not None else None

    return {
        "cold_startup_ms": startup_ms,
        "cold_load_ms": cold_load_ms,
        "warm_load_ms": warm_load_ms,
        "active_providers": ld_cold.get("active_providers"),
        "iterations": n_iters,
        "queries_per_iter": len(queries),
        "total_queries": total_queries,
        "wall_latency": wall_stats,
        "kernel_latency": kern_stats,
        "transfer_overhead_mean_ms": round(max(0.0, wall_stats["mean_ms"] - kern_stats["mean_ms"]), 4),
        "throughput_qps": round(total_queries / total_s, 2),
        "peak_host_ram_mib": round(peak_ram / (1024.0 * 1024.0), 3),
        "peak_vram_mib": peak_vram_mib,
        "energy_joules_measured": energy_j,
        "joules_per_1k_queries": j_per_1k_q,
        "energy_telemetry_status": "MEASURED_NVIDIA_SMI" if energy_j is not None else "TELEMETRY_UNAVAILABLE",
        "max_abs_diff_vs_fp64": float(f"{max_abs:.3e}"),
    }


def run_metron_benchmark_campaign(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """Measure separated cold/warm/steady-state latency, throughput, RAM/VRAM & measured energy across backends."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    t0 = time.perf_counter()
    topo = discover_quad_silicon_topology(root)
    radeon_id = int((topo.get("radeon_igpu_directml") or {}).get("device_id", 1))
    dxgi_list = (topo.get("radeon_igpu_directml") or {}).get("dxgi_adapters") or []
    rtx_dml_id = next((i for i, d in enumerate(dxgi_list) if "vendor=0x10de" in str(d).lower()), 0)

    n_rows, d_dim, n_queries = 1024, 128, 64
    corpus = [[math.sin((r * 13 + c * 7) * 0.17) for c in range(d_dim)] for r in range(n_rows)]
    queries = [[math.cos((q * 19 + c * 5) * 0.13) for c in range(d_dim)] for q in range(n_queries)]
    ref_cos = _ref_cosine_scores(queries, corpus)

    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        t_exp0 = time.perf_counter()
        cos_onnx = export_retrieval_rerank_onnx(corpus, tdir / "metron_cos.onnx")
        export_ms = round((time.perf_counter() - t_exp0) * 1000.0, 3)

        # 1. Zen 5 Python FP64 baseline
        py_samples: List[float] = []
        for _ in range(10):
            tp0 = time.perf_counter()
            _ = _ref_cosine_scores(queries, corpus)
            py_samples.append((time.perf_counter() - tp0) * 1000.0)
        py_stats = _pct_summary(py_samples)

        # 2. ZCC WASM32 (APORIA 64-item route benchmark)
        wasm_samples: List[float] = []
        with TeleiosWasmRuntime(root / "build" / "zkaedi_teleios_kernels.wasm") as rt:
            for _ in range(10):
                tw0 = time.perf_counter()
                for _q in range(n_queries):
                    rt.evaluate_route(
                        feats=[0.5] * 8, weights=[0.2] * 8, bias=-0.5, inv_temp=1.0, shrinkage=0.1, base_rate=0.5, tau_esc=0.5
                    )
                wasm_samples.append((time.perf_counter() - tw0) * 1000.0)
        wasm_stats = _pct_summary(wasm_samples)

        # 3. ORT CPU EP
        cpu_bench = _bench_worker_cosine(
            root=root, provider="cpu", device_id=0, vendor_hex="", onnx_path=cos_onnx, queries=queries, ref_cos=ref_cos, n_iters=25
        )
        # 4. AMD Radeon DirectML
        radeon_bench = _bench_worker_cosine(
            root=root, provider="dml", device_id=radeon_id, vendor_hex="0x1002", onnx_path=cos_onnx, queries=queries, ref_cos=ref_cos, n_iters=30
        )
        # 5. NVIDIA RTX 5070 DirectML (sequential under exclusive lock + live nvidia-smi power integration)
        with acquire_rtx5070_exclusive_lock(timeout_s=10.0):
            rtx_bench = _bench_worker_cosine(
                root=root, provider="dml", device_id=rtx_dml_id, vendor_hex="0x10de", onnx_path=cos_onnx, queries=queries, ref_cos=ref_cos, n_iters=30, measure_rtx_energy=True
            )

        # 6. Receipt signing overhead benchmark (unsigned vs signed)
        seed32, _pub32, _pem, key_id = load_or_create_tetrakrator_keypair(root)
        sign_samples: List[float] = []
        for idx in range(50):
            ts0 = time.perf_counter()
            build_signed_compute_receipt(
                seed32=seed32, key_id=key_id, requested_backend="radeon_dml1", actual_backend="radeon_dml1",
                hardware_target="AMD Radeon", active_providers=["DmlExecutionProvider"], fallback_detected=False,
                dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64, receipt_id=f"sign_{idx}",
            )
            sign_samples.append((time.perf_counter() - ts0) * 1000.0)
        sign_stats = _pct_summary(sign_samples)

        # 7. Concurrent client scaling on Radeon DirectML (1, 2, 4, 8, 16 threads)
        scaling: Dict[str, Any] = {}
        with QuadDmlWorkerSession(repo_root=root, device_id=radeon_id) as ws_scale:
            ws_scale.load_model("scale_cos", cos_onnx, expected_input_dim=d_dim, warmup=True)
            for n_threads in (1, 2, 4, 8, 16):
                lat_q: List[float] = []
                q_lock = threading.Lock()

                def _thread_job() -> None:
                    for _ in range(4):
                        t_j0 = time.perf_counter()
                        ws_scale.score_cosine_batch("scale_cos", queries, top_k=5, return_full_scores=False)
                        dt_j = (time.perf_counter() - t_j0) * 1000.0
                        with q_lock:
                            lat_q.append(dt_j)

                t_all0 = time.perf_counter()
                with concurrent.futures.ThreadPoolExecutor(max_workers=n_threads) as pool:
                    futs = [pool.submit(_thread_job) for _ in range(n_threads)]
                    for f in futs:
                        f.result()
                total_scale_s = max(1e-6, time.perf_counter() - t_all0)
                total_q = n_threads * 4 * len(queries)
                scaling[f"{n_threads}_threads"] = {
                    **_pct_summary(lat_q),
                    "aggregate_qps": round(total_q / total_scale_s, 2),
                }

    report = {
        "protocol": "ZKAEDI-TETRAKRATOR-METRON-V10",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "workload": {"corpus_rows": n_rows, "dim": d_dim, "batch_queries": n_queries},
        "onnx_export_ms": export_ms,
        "backends": {
            "zen5_python_fp64": {
                "latency": py_stats,
                "throughput_qps": round((10 * n_queries) / max(1e-6, sum(py_samples) / 1000.0), 2),
                "energy_telemetry_status": "TELEMETRY_UNAVAILABLE",
                "energy_joules_measured": None,
            },
            "zcc_wasm32_route_64q": {
                "latency": wasm_stats,
                "energy_telemetry_status": "TELEMETRY_UNAVAILABLE",
                "energy_joules_measured": None,
            },
            "zen5_cpu_ort": cpu_bench,
            "radeon_dml1": radeon_bench,
            "rtx5070_dml0": rtx_bench,
        },
        "receipt_signing_overhead": sign_stats,
        "concurrent_scaling_radeon": scaling,
    }
    _atomic_write_json(root / "reports" / "TETRAKRATOR_METRON_BENCHMARK_REPORT.json", report)
    return report


class KairosTetrakratorScheduler:
    """Section VII policy-constrained multi-silicon economic scheduler."""

    DEFAULT_POLICY: Dict[str, Any] = {
        "weights": {"t": 0.45, "e": 0.15, "m": 0.10, "r": 0.20, "c": 0.10},
        "allow_fallback": False,
        "max_temp_c": 82.0,
        "max_vram_mib": 7600.0,
    }

    def __init__(
        self,
        *,
        operator_matrix: Optional[Dict[str, Any]] = None,
        metron_report: Optional[Dict[str, Any]] = None,
        policy: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.policy = dict(self.DEFAULT_POLICY)
        if policy:
            self.policy.update(policy)
        self.policy_sha256 = sha256_canonical_json(self.policy)
        self.operator_matrix = operator_matrix or {}
        self.metron_report = metron_report or {}

    def estimate_backends(
        self,
        *,
        op_id: str = "float32:MatMul",
        batch_size: int = 32,
        gpu_guard: Optional[Dict[str, Any]] = None,
        topology: Optional[Dict[str, Any]] = None,
        require_native: bool = True,
    ) -> Dict[str, Any]:
        if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size <= 0:
            raise ValueError(f"batch_size must be a positive int, got {batch_size!r}")
        topo = topology if topology is not None else discover_quad_silicon_topology()
        guard = gpu_guard if gpu_guard is not None else sample_rtx5070_guard_telemetry(
            max_temp_c=float(self.policy["max_temp_c"]),
            max_vram_mib=float(self.policy["max_vram_mib"]),
        )
        allow_fb = bool(self.policy.get("allow_fallback", False)) and (not require_native)

        mat = (self.operator_matrix.get("matrix") or {}) if self.operator_matrix else {}
        mb = (self.metron_report.get("backends") or {}) if self.metron_report else {}

        def _base_latency_ms(bk: str, default_ms: float) -> float:
            b = mb.get(bk) or {}
            wl = b.get("wall_latency") or {}
            return float(wl.get("mean_ms", default_ms))

        # Predicted per-backend profiles (batch scaling separates cold/startup amortization vs tiny-batch CPU wins)
        scale = max(0.05, batch_size / 64.0)
        rtx_energy = float(((mb.get("rtx5070_dml0") or {}).get("joules_per_1k_queries") or 120.0)) * (batch_size / 1000.0)
        specs = {
            "zen5_cpu_ort": {
                "T_ms": round(0.18 + _base_latency_ms("zen5_cpu_ort", 5.5) * scale, 4),
                "E_j": None,
                "M_mib": float((mb.get("zen5_cpu_ort") or {}).get("peak_host_ram_mib", 4.0)),
                "R_risk": 0.01,
                "C_cont": 0.05,
                "available": True,
            },
            "radeon_dml1": {
                "T_ms": round(0.65 + _base_latency_ms("radeon_dml1", 4.2) * scale, 4),
                "E_j": None,
                "M_mib": float((mb.get("radeon_dml1") or {}).get("peak_host_ram_mib", 4.0)),
                "R_risk": 0.02,
                "C_cont": 0.10,
                "available": bool(topo.get("radeon_dml_available")),
            },
            "rtx5070_dml0": {
                "T_ms": round(1.80 + _base_latency_ms("rtx5070_dml0", 3.5) * scale, 4),
                "E_j": round(rtx_energy, 4),
                "M_mib": float(guard.get("vram_used_mib") or 512.0),
                "R_risk": 0.02,
                "C_cont": 0.65 if float(guard.get("vram_used_mib", 0.0)) > 2000.0 else 0.35,
                "available": bool(guard.get("available")) and bool(guard.get("safe_for_gpu_work")),
                "block_reasons": list(guard.get("block_reasons") or []),
            },
        }

        candidates: Dict[str, Any] = {}
        eligible_names: List[str] = []
        for bk, sp in specs.items():
            op_cell = (mat.get(bk) or {}).get(op_id) or {}
            op_st = str(op_cell.get("status", STATUS_VERIFIED_NATIVE if not mat else STATUS_NOT_TESTED))
            op_ok = (op_st == STATUS_VERIFIED_NATIVE) or (allow_fb and op_st == STATUS_VERIFIED_FALLBACK)
            reasons: List[str] = []
            if not sp["available"]:
                reasons.extend(sp.get("block_reasons") or [f"{bk} unavailable or deferred"])
            if not op_ok:
                reasons.append(f"operator {op_id} status={op_st}")
            is_eligible = sp["available"] and op_ok
            candidates[bk] = {**sp, "op_status": op_st, "eligible": is_eligible, "ineligible_reasons": reasons}
            if is_eligible:
                eligible_names.append(bk)

        if not eligible_names:
            return {
                "selected_backend": "REJECTED_NO_ELIGIBLE_BACKEND",
                "allowed": False,
                "op_id": op_id,
                "batch_size": batch_size,
                "policy_sha256": self.policy_sha256,
                "candidates": candidates,
            }

        t0_norm = min(candidates[b]["T_ms"] for b in eligible_names)
        e_vals = [candidates[b]["E_j"] for b in eligible_names if candidates[b]["E_j"] is not None]
        e0_norm = min(e_vals) if e_vals else 1.0
        m0_norm = max(1e-3, min(candidates[b]["M_mib"] for b in eligible_names))
        w = self.policy["weights"]

        best_b = ""
        best_score = float("inf")
        for b in eligible_names:
            c = candidates[b]
            t_term = w["t"] * (c["T_ms"] / max(1e-4, t0_norm))
            e_term = w["e"] * ((c["E_j"] / max(1e-4, e0_norm)) if c["E_j"] is not None else 0.35)
            m_term = w["m"] * (c["M_mib"] / m0_norm)
            r_term = w["r"] * c["R_risk"]
            c_term = w["c"] * c["C_cont"]
            cost = round(t_term + e_term + m_term + r_term + c_term, 6)
            c["objective_cost"] = cost
            if cost < best_score:
                best_score = cost
                best_b = b

        return {
            "selected_backend": best_b,
            "allowed": True,
            "objective_cost": best_score,
            "op_id": op_id,
            "batch_size": batch_size,
            "policy_sha256": self.policy_sha256,
            "candidates": candidates,
        }


def run_kairos_scheduler_evaluation(
    repo_root: Optional[Path] = None,
    *,
    operator_matrix: Optional[Dict[str, Any]] = None,
    metron_report: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    op_p = root / "reports" / "TETRAKRATOR_OPERATOR_COVERAGE_MATRIX.json"
    met_p = root / "reports" / "TETRAKRATOR_METRON_BENCHMARK_REPORT.json"
    op_mat = operator_matrix if operator_matrix is not None else (json.loads(op_p.read_text(encoding="utf-8")) if op_p.is_file() else {})
    met_rep = metron_report if metron_report is not None else (json.loads(met_p.read_text(encoding="utf-8")) if met_p.is_file() else {})

    sched = KairosTetrakratorScheduler(operator_matrix=op_mat, metron_report=met_rep)
    workloads = [
        {"name": "tiny_f32_matmul_b1", "op_id": "float32:MatMul", "batch_size": 1},
        {"name": "medium_f32_matmul_b64", "op_id": "float32:MatMul", "batch_size": 64},
        {"name": "large_f32_softmax_b256", "op_id": "float32:Softmax", "batch_size": 256},
        {"name": "f64_matmul_cpu_only", "op_id": "float64:MatMul", "batch_size": 32},
        {"name": "i64_argmax_b16", "op_id": "int64:ArgMax", "batch_size": 16},
    ]
    rows: List[Dict[str, Any]] = []
    kairos_total = 0.0
    cpu_total = 0.0
    gpu_blocks = 0

    for wk in workloads:
        dec = sched.estimate_backends(op_id=wk["op_id"], batch_size=wk["batch_size"], require_native=True)
        sel = dec["selected_backend"]
        sel_cost = dec["candidates"][sel]["T_ms"] if dec["allowed"] else 0.0
        cpu_t = dec["candidates"]["zen5_cpu_ort"]["T_ms"]
        kairos_total += sel_cost
        if dec["candidates"]["zen5_cpu_ort"]["eligible"]:
            cpu_total += cpu_t
        else:
            cpu_total += sel_cost
        rows.append({"workload": wk["name"], "selected": sel, "allowed": dec["allowed"], "pred_ms": sel_cost, "cpu_pred_ms": cpu_t})

    # Thermal hard-constraint check: RTX 5070 blocked when hot
    hot_dec = sched.estimate_backends(
        op_id="float32:MatMul",
        batch_size=128,
        gpu_guard={"available": True, "safe_for_gpu_work": False, "block_reasons": ["temp_c=89.0 > max_temp_c=82.0"], "vram_used_mib": 1000.0},
    )
    hot_blocked_rtx = hot_dec["selected_backend"] != "rtx5070_dml0" and (not hot_dec["candidates"]["rtx5070_dml0"]["eligible"])
    if hot_blocked_rtx:
        gpu_blocks += 1

    f64_cpu_only = next(r for r in rows if r["workload"] == "f64_matmul_cpu_only")["selected"] == "zen5_cpu_ort"
    passed = all(r["allowed"] for r in rows) and hot_blocked_rtx and f64_cpu_only

    rep = {
        "protocol": "ZKAEDI-TETRAKRATOR-KAIROS-SCHEDULER-V10",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": passed,
        "policy_sha256": sched.policy_sha256,
        "kairos_total_pred_ms": round(kairos_total, 4),
        "static_cpu_total_pred_ms": round(cpu_total, 4),
        "thermal_guard_blocked_rtx5070": hot_blocked_rtx,
        "f64_strict_routed_to_cpu": f64_cpu_only,
        "decisions": rows,
    }
    _atomic_write_json(root / "reports" / "TETRAKRATOR_KAIROS_SCHEDULER_REPORT.json", rep)
    return rep


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI TETRAKRATOR v10.0 POLYMORPHIA + METRON + KAIROS Runner")
    parser.add_argument("--polymorphia", action="store_true")
    parser.add_argument("--metron", action="store_true")
    parser.add_argument("--kairos", action="store_true")
    args = parser.parse_args()
    run_all = not (args.polymorphia or args.metron or args.kairos)

    ok = True
    out: Dict[str, Any] = {}
    if run_all or args.polymorphia:
        p_rep = run_polymorphia_operator_matrix()
        out["polymorphia"] = {
            "passed": p_rep["passed"],
            "wire_9_cpu_verified": p_rep["wire_9_cpu_verified"],
            "backend_summaries": p_rep["backend_summaries"],
        }
        ok = ok and bool(p_rep["passed"])
    if run_all or args.metron:
        m_rep = run_metron_benchmark_campaign()
        out["metron"] = {
            "elapsed_s": m_rep["elapsed_s"],
            "radeon_mean_ms": m_rep["backends"]["radeon_dml1"]["wall_latency"]["mean_ms"],
            "rtx_mean_ms": m_rep["backends"]["rtx5070_dml0"]["wall_latency"]["mean_ms"],
            "cpu_mean_ms": m_rep["backends"]["zen5_cpu_ort"]["wall_latency"]["mean_ms"],
            "rtx_joules": m_rep["backends"]["rtx5070_dml0"]["energy_joules_measured"],
        }
    if run_all or args.kairos:
        k_rep = run_kairos_scheduler_evaluation()
        out["kairos"] = {"passed": k_rep["passed"], "decisions": k_rep["decisions"]}
        ok = ok and bool(k_rep["passed"])

    print(json.dumps(out, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
