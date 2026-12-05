#!/usr/bin/env python3
"""ZKAEDI TETRAKRATOR v10.1 — ORTHOTES I: Independent High-Precision & Exact Numerical Oracle."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_EVEN, localcontext
import math
import struct
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

INT_BOUNDS: Dict[str, Tuple[int, int]] = {
    "int8": (-128, 127),
    "int16": (-32768, 32767),
    "int32": (-2_147_483_648, 2_147_483_647),
    "int64": (-9_223_372_036_854_775_808, 9_223_372_036_854_775_807),
    "uint8": (0, 255),
}
FLOAT_DTYPES = frozenset({"float16", "float32", "float64"})
ALL_WIRE_DTYPES = frozenset(INT_BOUNDS.keys()) | FLOAT_DTYPES | {"bool"}

# Preregistered dtype-specific error budgets (never relaxed post-observation)
DTYPE_NUMERICAL_CONTRACTS: Dict[str, Dict[str, Any]] = {
    "float16": {"atol": 1e-2, "rtol": 1e-2, "max_ulp": 8, "exact": False, "reference_backend": "python_decimal50_ieee754"},
    "float32": {"atol": 1e-5, "rtol": 1e-4, "max_ulp": 16, "exact": False, "reference_backend": "python_decimal50_ieee754"},
    "float64": {"atol": 1e-12, "rtol": 1e-11, "max_ulp": 16, "exact": False, "reference_backend": "python_decimal50_ieee754"},
    "int8": {"atol": 0.0, "rtol": 0.0, "max_ulp": 0, "exact": True, "reference_backend": "python_exact_int"},
    "int16": {"atol": 0.0, "rtol": 0.0, "max_ulp": 0, "exact": True, "reference_backend": "python_exact_int"},
    "int32": {"atol": 0.0, "rtol": 0.0, "max_ulp": 0, "exact": True, "reference_backend": "python_exact_int"},
    "int64": {"atol": 0.0, "rtol": 0.0, "max_ulp": 0, "exact": True, "reference_backend": "python_exact_int"},
    "uint8": {"atol": 0.0, "rtol": 0.0, "max_ulp": 0, "exact": True, "reference_backend": "python_exact_int"},
    "bool": {"atol": 0.0, "rtol": 0.0, "max_ulp": 0, "exact": True, "reference_backend": "python_exact_bool"},
}

EXECUTION_STATUS_TAXONOMY: Tuple[str, ...] = (
    "VERIFIED_NATIVE",
    "VERIFIED_FALLBACK",
    "NOT_SUPPORTED",
    "NOT_TESTED",
    "FAILED",
)


def classify_execution_status(
    *,
    supported: bool,
    executed: bool,
    tolerance_passed: bool,
    fallback_detected: bool,
) -> str:
    """Classify outcome strictly into the 5-state ORTHOTES/POLYMORPHIA taxonomy."""
    if not supported:
        return "NOT_SUPPORTED"
    if not executed:
        return "NOT_TESTED"
    if not tolerance_passed:
        return "FAILED"
    return "VERIFIED_FALLBACK" if fallback_detected else "VERIFIED_NATIVE"


def quantize_float_scalar(val: Any, dtype: str) -> float:
    """Round an arbitrary finite numeric value to IEEE-754 binary16/binary32/binary64."""
    if dtype == "float16":
        return float(struct.unpack("<e", struct.pack("<e", float(val)))[0])
    if dtype == "float32":
        return float(struct.unpack("<f", struct.pack("<f", float(val)))[0])
    if dtype == "float64":
        return float(struct.unpack("<d", struct.pack("<d", float(val)))[0])
    raise ValueError(f"Unsupported float dtype: {dtype!r}")


def quantize_int_scalar(val: Any, dtype: str) -> int:
    lo, hi = INT_BOUNDS[dtype]
    if isinstance(val, bool):
        iv = 1 if val else 0
    elif isinstance(val, int):
        iv = val
    elif isinstance(val, Decimal):
        iv = int(val)
    elif isinstance(val, float):
        if not math.isfinite(val):
            raise ValueError(f"Non-finite float cannot cast to {dtype}: {val!r}")
        iv = int(val)
    else:
        raise ValueError(f"Unsupported value for {dtype}: {val!r}")
    if iv < lo or iv > hi:
        raise ValueError(f"Integer overflow for {dtype}: {iv} not in [{lo}, {hi}]")
    return iv


def ulp_diff(a: float, b: float, dtype: str) -> int:
    if dtype == "float16":
        ia = struct.unpack("<h", struct.pack("<e", float(a)))[0]
        ib = struct.unpack("<h", struct.pack("<e", float(b)))[0]
        if ia < 0:
            ia = 0x8000 - ia
        if ib < 0:
            ib = 0x8000 - ib
        return abs(ia - ib)
    if dtype == "float64":
        ia = struct.unpack("<q", struct.pack("<d", float(a)))[0]
        ib = struct.unpack("<q", struct.pack("<d", float(b)))[0]
        if ia < 0:
            ia = 0x8000000000000000 - ia
        if ib < 0:
            ib = 0x8000000000000000 - ib
        return abs(ia - ib)
    ia = struct.unpack("<i", struct.pack("<f", float(a)))[0]
    ib = struct.unpack("<i", struct.pack("<f", float(b)))[0]
    if ia < 0:
        ia = 0x80000000 - ia
    if ib < 0:
        ib = 0x80000000 - ib
    return abs(ia - ib)


def _to_decimal(val: Any) -> Decimal:
    if isinstance(val, Decimal):
        return val
    if isinstance(val, bool):
        return Decimal(1 if val else 0)
    if isinstance(val, int):
        return Decimal(val)
    if isinstance(val, float):
        if not math.isfinite(val):
            raise ValueError(f"Non-finite float: {val!r}")
        return Decimal(repr(val))
    raise ValueError(f"Unsupported scalar type: {type(val).__name__}")


def ref_identity(values: Sequence[Any], dtype: str) -> List[Any]:
    if dtype == "bool":
        return [bool(v) for v in values]
    if dtype in INT_BOUNDS:
        return [quantize_int_scalar(v, dtype) for v in values]
    if dtype in FLOAT_DTYPES:
        return [quantize_float_scalar(v, dtype) for v in values]
    raise ValueError(f"Unsupported dtype: {dtype!r}")


def ref_add_rows(rows: Sequence[Sequence[Any]], bias: Sequence[Any], dtype: str) -> List[List[Any]]:
    if not rows:
        return []
    ncols = len(rows[0])
    if len(bias) != ncols:
        raise ValueError(f"Add bias length {len(bias)} != {ncols}")
    if dtype == "bool":
        raise ValueError("Add arithmetic is undefined on bool")
    if dtype in INT_BOUNDS:
        b_ints = [quantize_int_scalar(v, dtype) for v in bias]
        return [[quantize_int_scalar(quantize_int_scalar(x, dtype) + b_ints[j], dtype) for j, x in enumerate(r)] for r in rows]
    with localcontext() as ctx:
        ctx.prec = 50
        ctx.rounding = ROUND_HALF_EVEN
        b_dec = [_to_decimal(v) for v in bias]
        return [[quantize_float_scalar(float(_to_decimal(x) + b_dec[j]), dtype) for j, x in enumerate(r)] for r in rows]


def ref_matmul(a_mat: Sequence[Sequence[Any]], b_mat: Sequence[Sequence[Any]], dtype: str) -> List[List[Any]]:
    if not a_mat or not b_mat:
        raise ValueError("MatMul requires non-empty 2D matrices")
    rows_a = len(a_mat)
    cols_a = len(a_mat[0])
    if len(b_mat) != cols_a:
        raise ValueError(f"MatMul shape mismatch: ({rows_a}, {cols_a}) x ({len(b_mat)}, ...)")
    cols_b = len(b_mat[0])
    if any(len(r) != cols_a for r in a_mat) or any(len(r) != cols_b for r in b_mat):
        raise ValueError("MatMul inputs must be rectangular")
    if dtype in INT_BOUNDS:
        out: List[List[int]] = []
        for i in range(rows_a):
            row_out: List[int] = []
            for j in range(cols_b):
                acc = 0
                for k in range(cols_a):
                    acc += quantize_int_scalar(a_mat[i][k], dtype) * quantize_int_scalar(b_mat[k][j], dtype)
                row_out.append(quantize_int_scalar(acc, dtype))
            out.append(row_out)
        return out
    if dtype in FLOAT_DTYPES:
        with localcontext() as ctx:
            ctx.prec = 50
            ctx.rounding = ROUND_HALF_EVEN
            out_f: List[List[float]] = []
            for i in range(rows_a):
                row_f: List[float] = []
                for j in range(cols_b):
                    acc_d = Decimal(0)
                    for k in range(cols_a):
                        acc_d += _to_decimal(a_mat[i][k]) * _to_decimal(b_mat[k][j])
                    row_f.append(quantize_float_scalar(float(acc_d), dtype))
                out_f.append(row_f)
            return out_f
    raise ValueError(f"MatMul unsupported for dtype={dtype!r}")


def ref_reduce_sum(values_2d: Sequence[Sequence[Any]], dtype: str) -> List[Any]:
    if not values_2d:
        return []
    if dtype in INT_BOUNDS:
        return [quantize_int_scalar(sum(quantize_int_scalar(x, dtype) for x in row), dtype) for row in values_2d]
    if dtype in FLOAT_DTYPES:
        with localcontext() as ctx:
            ctx.prec = 50
            ctx.rounding = ROUND_HALF_EVEN
            out: List[float] = []
            for row in values_2d:
                acc = Decimal(0)
                for x in row:
                    acc += _to_decimal(x)
                out.append(quantize_float_scalar(float(acc), dtype))
            return out
    raise ValueError(f"ReduceSum unsupported for dtype={dtype!r}")


def ref_cast(values: Sequence[Any], from_dtype: str, to_dtype: str) -> List[Any]:
    src = ref_identity(values, from_dtype)
    if to_dtype == "bool":
        return [bool(v) for v in src]
    if to_dtype in INT_BOUNDS:
        return [quantize_int_scalar(int(v) if isinstance(v, (bool, int)) else int(float(v)), to_dtype) for v in src]
    if to_dtype in FLOAT_DTYPES:
        return [quantize_float_scalar(float(int(v) if isinstance(v, bool) else v), to_dtype) for v in src]
    raise ValueError(f"Unsupported Cast target dtype: {to_dtype!r}")


def ref_topk(scores_2d: Sequence[Sequence[Any]], top_k: int) -> Tuple[List[List[int]], List[List[float]]]:
    idx_out: List[List[int]] = []
    val_out: List[List[float]] = []
    for row in scores_2d:
        k_eff = min(int(top_k), len(row))
        ranked = sorted(enumerate(row), key=lambda kv: (-float(kv[1]), kv[0]))[:k_eff]
        idx_out.append([int(i) for i, _v in ranked])
        val_out.append([float(v) for _i, v in ranked])
    return idx_out, val_out


def ref_aporia_v5_batch(
    signals_2d: Sequence[Sequence[float]],
    weights_vec: Sequence[float],
    bias_val: float,
    temperature_val: float,
    shrinkage_val: float,
    base_rate_val: float,
) -> List[float]:
    """Independent Decimal(50)-accumulated APORIA V5 calibrated sigmoid reference."""
    with localcontext() as ctx:
        ctx.prec = 50
        ctx.rounding = ROUND_HALF_EVEN
        w_dec = [_to_decimal(w) for w in weights_vec]
        b_d = _to_decimal(bias_val)
        temp_d = _to_decimal(temperature_val)
        shr_d = _to_decimal(shrinkage_val)
        base_d = _to_decimal(base_rate_val)
        if temp_d <= 0:
            raise ValueError("temperature_val must be > 0")
        one_minus_shr = Decimal(1) - shr_d
        out: List[float] = []
        for row in signals_2d:
            if len(row) != len(w_dec):
                raise ValueError(f"signal width {len(row)} != {len(w_dec)}")
            dot = Decimal(0)
            for s, w in zip(row, w_dec):
                dot += _to_decimal(s) * w
            z = float((dot + b_d) / temp_d)
            if z >= 0.0:
                ez = math.exp(-max(-700.0, min(700.0, z)))
                sig = Decimal(1) / (Decimal(1) + Decimal(repr(ez)))
            else:
                ez = math.exp(max(-700.0, min(700.0, z)))
                sig = Decimal(repr(ez)) / (Decimal(1) + Decimal(repr(ez)))
            prob = one_minus_shr * sig + shr_d * base_d
            out.append(float(prob))
        return out


def verify_numerical_contract(
    dtype: str,
    got: Sequence[Any],
    expected: Sequence[Any],
    *,
    atol: Optional[float] = None,
    rtol: Optional[float] = None,
    max_ulp_limit: Optional[int] = None,
) -> Dict[str, Any]:
    """Verify computed outputs against expected reference using dtype-exact or ULP-bounded contracts."""
    if dtype not in ALL_WIRE_DTYPES:
        raise ValueError(f"Unsupported contract dtype: {dtype!r}")
    spec = DTYPE_NUMERICAL_CONTRACTS[dtype]
    ref_backend = str(spec["reference_backend"])

    if len(got) != len(expected):
        return {
            "passed": False,
            "dtype": dtype,
            "reference_backend": ref_backend,
            "max_abs_diff": float("inf"),
            "max_rel_diff": float("inf"),
            "max_ulp_diff": (1 << 60),
            "reason": f"length mismatch: got {len(got)} != expected {len(expected)}",
        }

    if dtype == "bool":
        mismatches = 0
        for g_v, e_v in zip(got, expected):
            if not isinstance(g_v, bool) or g_v is not bool(e_v):
                mismatches += 1
        ok = mismatches == 0
        return {
            "passed": ok,
            "dtype": dtype,
            "reference_backend": ref_backend,
            "max_abs_diff": 0.0 if ok else float(mismatches),
            "max_rel_diff": 0.0 if ok else 1.0,
            "max_ulp_diff": 0 if ok else mismatches,
            "reason": "exact_bool_match" if ok else f"bool_mismatches:{mismatches}",
        }

    if dtype in INT_BOUNDS:
        max_abs_int = 0
        for g_v, e_v in zip(got, expected):
            if isinstance(g_v, bool) or not isinstance(g_v, int):
                return {
                    "passed": False,
                    "dtype": dtype,
                    "reference_backend": ref_backend,
                    "max_abs_diff": 1e30,
                    "max_rel_diff": 1.0,
                    "max_ulp_diff": (1 << 60),
                    "reason": f"non_integer_output:{type(g_v).__name__}",
                }
            diff = abs(int(g_v) - int(e_v))
            if diff > max_abs_int:
                max_abs_int = diff
        ok = max_abs_int == 0
        # Keep JSON-safe max_abs_diff float representation while preserving exact max_abs_int_diff string/int!
        return {
            "passed": ok,
            "dtype": dtype,
            "reference_backend": ref_backend,
            "max_abs_diff": float(max_abs_int) if max_abs_int < (1 << 53) else float(1 << 53),
            "max_abs_int_diff": int(max_abs_int),
            "max_rel_diff": 0.0 if ok else 1.0,
            "max_ulp_diff": int(max_abs_int) if max_abs_int < (1 << 60) else (1 << 60),
            "reason": "exact_integer_match" if ok else f"integer_mismatch_max_diff:{max_abs_int}",
        }

    eff_atol = float(spec["atol"] if atol is None else atol)
    eff_rtol = float(spec["rtol"] if rtol is None else rtol)
    eff_ulp = int(spec["max_ulp"] if max_ulp_limit is None else max_ulp_limit)

    max_abs = 0.0
    max_rel = 0.0
    max_ulp_seen = 0
    elem_failed = False
    for g_v, e_v in zip(got, expected):
        if isinstance(g_v, bool) or not isinstance(g_v, (int, float)):
            return {
                "passed": False,
                "dtype": dtype,
                "reference_backend": ref_backend,
                "max_abs_diff": float("inf"),
                "max_rel_diff": float("inf"),
                "max_ulp_diff": (1 << 60),
                "reason": f"non_numeric_float_output:{type(g_v).__name__}",
            }
        fg = float(g_v)
        fe = float(e_v)
        if not (math.isfinite(fg) and math.isfinite(fe)):
            return {
                "passed": False,
                "dtype": dtype,
                "reference_backend": ref_backend,
                "max_abs_diff": float("inf"),
                "max_rel_diff": float("inf"),
                "max_ulp_diff": (1 << 60),
                "reason": "non_finite_output",
            }
        ad = abs(fg - fe)
        rd = ad / max(1e-12, abs(fe))
        u = ulp_diff(fg, fe, dtype)
        max_abs = max(max_abs, ad)
        max_rel = max(max_rel, rd)
        max_ulp_seen = max(max_ulp_seen, u)
        within_tol = (ad <= eff_atol + eff_rtol * abs(fe))
        within_ulp = (ad <= eff_atol) or (u <= eff_ulp)
        if not (within_tol and within_ulp):
            elem_failed = True

    return {
        "passed": not elem_failed,
        "dtype": dtype,
        "reference_backend": ref_backend,
        "max_abs_diff": float(f"{max_abs:.6e}"),
        "max_rel_diff": float(f"{max_rel:.6e}"),
        "max_ulp_diff": int(max_ulp_seen),
        "reason": "float_contract_passed" if not elem_failed else f"tolerance_exceeded:abs={max_abs:.3e},rel={max_rel:.3e},ulp={max_ulp_seen}",
    }
