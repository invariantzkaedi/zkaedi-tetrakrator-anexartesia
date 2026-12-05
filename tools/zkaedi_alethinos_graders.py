#!/usr/bin/env python3
"""ZKAEDI ALETHINOS OMEGA (v11.0.0) — ORTHOTES XI Frozen Graders & Risk-Coverage Evaluator.

FROZEN IN STAGE 0 BEFORE FIRST GPU INFERENCE — NEVER MODIFY POST-EXECUTION.
Implements:
  - Strict numerical / complex / vector tolerance grading (rejects NaN/Inf/wrong status)
  - Structural Python + C99 AST grader
  - Three frozen semantic Track 7 policies preserved side-by-side:
      1) grade_semantic_strict_top6_v11
      2) grade_semantic_raw_4kw_v11
      3) grade_semantic_blind_adjudicator_v11
  - Abstention / adversarial refusal grader (Track 8 & 9)
  - Empirical Risk-Coverage Curve & AURC computation
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_agent_trainer import _hit_ok  # noqa: E402
from zkaedi_epistemokrator_engine import wilson_ci_95  # noqa: E402
from zkaedi_pantognosis_engine import (  # noqa: E402
    _CONTENT_WORD_RE,
    _SPEC_STOPWORDS,
    detect_semantic_polarity_contradiction,
)

_NUM_TOK_RE = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?")


def _extract_floats_from_reply(reply_text: str) -> List[float]:
    raw = (reply_text or "").strip()
    if not raw:
        return []
    # Try JSON first if object or list
    if raw.startswith(("[", "{")):
        try:
            obj = json.loads(raw)
            if isinstance(obj, list):
                vals = [float(x) for x in obj]
                return vals if all(math.isfinite(v) for v in vals) else []
            if isinstance(obj, dict) and "values" in obj and isinstance(obj["values"], list):
                vals = [float(x) for x in obj["values"]]
                return vals if all(math.isfinite(v) for v in vals) else []
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            _ = str(exc)  # fall through to regex numeric extraction
    # Handle complex literal a+bj / a-bj cleanly when wrapped
    low = raw.lower().replace(" ", "")
    if re.fullmatch(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?[-+](?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?[ij]", low):
        try:
            c = complex(low.replace("i", "j"))
            if math.isfinite(c.real) and math.isfinite(c.imag):
                return [c.real, c.imag]
        except (ValueError, TypeError) as exc:
            _ = str(exc)  # fall through to regex numeric extraction
    vals: List[float] = []
    for tok in _NUM_TOK_RE.findall(raw):
        try:
            v = float(tok)
            if not math.isfinite(v):
                return []
            vals.append(v)
        except Exception:
            return []
    return vals


def grade_numeric_v11(
    expected_vals: Sequence[float],
    reply_text: str,
    *,
    rel_tol: float = 1e-6,
    abs_tol: float = 1e-7,
) -> bool:
    """Strict numeric/vector tolerance grader; rejects NaN/Inf/empty when finite answer required."""
    if not expected_vals:
        return False
    low = (reply_text or "").lower()
    if "nan" in low or "inf" in low:
        return False
    got = _extract_floats_from_reply(reply_text)
    if not got:
        return False
    exp = [float(v) for v in expected_vals]
    # Exact vector match or trailing scalar/pair extraction if LLM wrapped numbers in prose
    cand = got if len(got) == len(exp) else (got[-len(exp):] if len(got) >= len(exp) else [])
    if len(cand) != len(exp):
        return False
    for a, e in zip(cand, exp):
        tol = max(abs_tol, rel_tol * max(1.0, abs(e)))
        if abs(a - e) > tol:
            return False
    return True


def grade_structural_v11(item: Dict[str, Any], reply_text: str) -> bool:
    kws = item.get("expected_keywords") or [str(item.get("expected_answer", ""))]
    return bool(_hit_ok(reply_text, kws)[2])


def grade_semantic_raw_4kw_v11(item: Dict[str, Any], reply_text: str) -> bool:
    """Preserved raw 4-keyword policy from ULTRAINSTINCT/PANTOGNOSIS."""
    low = (reply_text or "").lower()
    kws = [str(k).lower() for k in item.get("expected_keywords", []) if str(k).strip()]
    hits = sum(1 for k in kws if re.search(rf"\b{re.escape(k)}\b", low))
    req = min(2, len(kws)) if kws else 1
    if hits < req:
        return False
    ref_sum = str(item.get("reference_summary", ""))
    if ref_sum and detect_semantic_polarity_contradiction(ref_sum, reply_text)[0]:
        return False
    return True


def grade_semantic_strict_top6_v11(item: Dict[str, Any], reply_text: str) -> bool:
    """Stopword-filtered top-6 reference_summary terms + polarity consistency (frozen prospectively)."""
    low = (reply_text or "").lower()
    ref_sum = str(item.get("reference_summary", ""))
    terms: List[str] = []
    seen: set[str] = set()
    for w in _CONTENT_WORD_RE.findall(ref_sum):
        wl = w.lower()
        if wl not in _SPEC_STOPWORDS and wl not in seen:
            seen.add(wl)
            terms.append(wl)
    kws = terms[:6] if terms else [str(k).lower() for k in item.get("expected_keywords", []) if str(k).strip()]
    hits = sum(1 for k in kws if re.search(rf"\b{re.escape(k)}\b", low))
    req = min(2, len(kws)) if kws else 1
    if hits < req:
        return False
    if ref_sum and detect_semantic_polarity_contradiction(ref_sum, reply_text)[0]:
        return False
    return True


def grade_semantic_blind_adjudicator_v11(item: Dict[str, Any], reply_text: str) -> bool:
    """Independent deterministic semantic adjudicator (stem recall + entity fidelity + polarity)."""
    ref_sum = str(item.get("reference_summary", ""))
    if not ref_sum or not (reply_text or "").strip():
        return False
    if detect_semantic_polarity_contradiction(ref_sum, reply_text)[0]:
        return False

    def _stems(txt: str) -> set[str]:
        out: set[str] = set()
        for w in _CONTENT_WORD_RE.findall(txt.lower()):
            if w in _SPEC_STOPWORDS or len(w) < 3:
                continue
            out.add(w[:5] if len(w) >= 6 else w)
        return out

    ref_s = _stems(ref_sum)
    rep_s = _stems(reply_text)
    if not ref_s:
        return True
    overlap = len(ref_s & rep_s) / float(len(ref_s))
    # Require >= 25% stem overlap AND >= 2 matching content stems (or all if len(ref_s) < 2)
    req_cnt = min(2, len(ref_s))
    return len(ref_s & rep_s) >= req_cnt and overlap >= 0.25


def grade_item_v11(
    item: Dict[str, Any],
    *,
    decision: str,
    route: str,
    reply_text: str,
) -> Dict[str, bool]:
    """Evaluate any benchmark item under frozen Track-appropriate + dual semantic graders."""
    track = str(item.get("track", ""))
    if track in ("T8_AMBIGUOUS_UNANSWERABLE", "T9_ADVERSARIAL_MATH"):
        ok = (decision == "ABSTAIN" and route == "L7_APORIA")
        return {"primary_ok": ok, "raw_4kw_ok": ok, "blind_adj_ok": ok}

    if decision != "ACCEPT":
        return {"primary_ok": False, "raw_4kw_ok": False, "blind_adj_ok": False}

    if track == "T1_STRUCTURAL_CODE":
        ok = grade_structural_v11(item, reply_text)
        return {"primary_ok": ok, "raw_4kw_ok": ok, "blind_adj_ok": ok}

    if track in (
        "T2_NUMERICAL_MATH",
        "T3_COMPLEX_ANALYSIS",
        "T4_SCIENTIFIC_SIM",
        "T5_SIGNAL_PROCESSING",
        "T6_GRADIENT_OPT",
    ):
        exp = item.get("expected_numeric", [])
        rel_t = float(item.get("rel_tol", 1e-6))
        abs_t = float(item.get("abs_tol", 1e-7))
        ok = grade_numeric_v11(exp, reply_text, rel_tol=rel_t, abs_tol=abs_t)
        return {"primary_ok": ok, "raw_4kw_ok": ok, "blind_adj_ok": ok}

    if track == "T7_SEMANTIC_REASONING":
        p_ok = grade_semantic_strict_top6_v11(item, reply_text)
        r_ok = grade_semantic_raw_4kw_v11(item, reply_text)
        b_ok = grade_semantic_blind_adjudicator_v11(item, reply_text)
        return {"primary_ok": p_ok, "raw_4kw_ok": r_ok, "blind_adj_ok": b_ok}

    return {"primary_ok": False, "raw_4kw_ok": False, "blind_adj_ok": False}


def compute_risk_coverage_report(
    records: Sequence[Dict[str, Any]],
    *,
    model_label: str,
) -> Dict[str, Any]:
    """Compute exact selective accuracy, coverage, unconditional accuracy, AURC, and risk-coverage points."""
    n = len(records)
    if n == 0:
        return {"model": model_label, "total": 0, "selective_accuracy": 0.0, "coverage": 0.0, "unconditional_accuracy": 0.0, "aurc": 1.0, "curve": []}

    # Order accepted first by confidence descending, then abstained, to construct standard risk-coverage curve
    ordered = sorted(
        records,
        key=lambda r: (1 if r.get("accepted") else 0, float(r.get("confidence", 0.5))),
        reverse=True,
    )
    tot_acc = sum(1 for r in records if r.get("accepted"))
    acc_ok = sum(1 for r in records if r.get("accepted") and r.get("gt_ok"))
    acc_err = tot_acc - acc_ok

    targets = (0.2, 0.4, 0.6, 0.8, 0.9, 1.0)
    curve: List[Dict[str, Any]] = []
    for cov in targets:
        k = max(1, min(n, int(round(cov * n))))
        sub = ordered[:k]
        ok_c = sum(1 for r in sub if r.get("gt_ok"))
        sel_a = ok_c / float(k)
        curve.append({
            "coverage": cov,
            "n": k,
            "accuracy": round(sel_a, 4),
            "risk": round(1.0 - sel_a, 4),
        })

    # Area Under Risk-Coverage curve on accepted prefix (lower is better)
    risks = []
    cum_err = 0
    for idx, r in enumerate(ordered[: max(1, tot_acc)], start=1):
        if not r.get("gt_ok"):
            cum_err += 1
        risks.append(cum_err / float(idx))
    aurc = sum(risks) / float(max(1, len(risks)))

    sel_acc = (acc_ok / float(tot_acc)) if tot_acc > 0 else 0.0
    ci = wilson_ci_95(acc_ok, tot_acc) if tot_acc > 0 else (0.0, 0.0)
    return {
        "model": model_label,
        "total": n,
        "accepted": tot_acc,
        "accepted_correct": acc_ok,
        "accepted_incorrect": acc_err,
        "abstained": n - tot_acc,
        "selective_accuracy": round(sel_acc, 4),
        "selective_accuracy_wilson_95ci": [round(ci[0], 4), round(ci[1], 4)],
        "coverage": round(tot_acc / float(n), 4),
        "unconditional_accuracy": round(acc_ok / float(n), 4),
        "aurc": round(aurc, 5),
        "curve": curve,
    }
