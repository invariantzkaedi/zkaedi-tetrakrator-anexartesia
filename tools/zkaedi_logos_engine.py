#!/usr/bin/env python3
"""Campaigns 3, 4 & 5 Engine: LOGOS 1000Q, PYKNOSIS IV, APORIA IV Multi-Signal Calibration & KAIROS III."""

from __future__ import annotations

import json
import math
import re
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
for _p in (str(TOOLS_DIR),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from zkaedi_agent_corpus import (  # noqa: E402
    _SFT_EVAL_ITEMS,
    _SFT_TRAIN_PAIRS,
    build_or_update_index,
    retrieve_chunks,
)
from zkaedi_core_agent import _sanitize_untrusted_chunk  # noqa: E402
from zkaedi_episteme import DEV_RETRIEVAL_BENCHMARK  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json  # noqa: E402
from zkaedi_phronesis import PHRONESIS_UNSEEN_42Q  # noqa: E402
from zkaedi_sophia import (  # noqa: E402
    _sigmoid,
    compute_auroc_auprc,
    compute_brier_nll_ece,
    extract_sophia_cpu_features,
    pyknosis_v2_pack_context,
    risk_coverage_curve,
)
from zkaedi_themis_auth import ActionType, CapabilityToken, ThemisAuthority  # noqa: E402

_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{1,}|-?\d+(?:\.\d+)?")
_ANSWER_TOK_RE = re.compile(r"-?\d+(?:\.\d+)?|[A-Za-z_][A-Za-z0-9_.-]{1,}")
_STOP_WORDS = frozenset(
    {
        "the", "and", "for", "with", "that", "this", "what", "which", "where", "when", "does",
        "from", "into", "inside", "value", "line", "name", "default", "assigned", "parameter",
        "constant", "literal", "symbol", "file", "filename", "function", "method", "class",
        "return", "returns", "exception", "raised", "initializes", "numeric", "begin", "finish",
        "defines", "define", "defined", "number", "start", "ending", "primary", "second", "base",
        "decorator", "module", "imports", "type", "in", "of", "to", "is", "by", "at", "an", "a",
    }
)


def _extract_query_terms(question: str) -> List[str]:
    terms: List[str] = []
    seen: set[str] = set()
    for raw in _IDENT_RE.findall(question):
        for piece in re.split(r"[.:/]", raw):
            pl = piece.strip().lower()
            if len(pl) >= 2 and pl not in _STOP_WORDS and pl not in seen:
                seen.add(pl)
                terms.append(pl)
    return terms


def _adaptive_ece(probs: Sequence[float], labels: Sequence[int], n_bins: int = 8) -> float:
    if not probs:
        return 0.0
    pairs = sorted(zip(probs, labels), key=lambda x: x[0])
    n = len(pairs)
    bsize = max(1, n // n_bins)
    ece = 0.0
    for i in range(0, n, bsize):
        chunk = pairs[i : i + bsize]
        if not chunk:
            continue
        conf = sum(p for p, _ in chunk) / float(len(chunk))
        acc = sum(y for _, y in chunk) / float(len(chunk))
        ece += (len(chunk) / float(n)) * abs(acc - conf)
    return round(ece, 4)


def pyknosis_v4_compress_context(
    repo_root: Path,
    db_path: Path,
    question: str,
    *,
    query_vec: Optional[Sequence[float]] = None,
    total_char_budget: int = 300,
    top_k: int = 2,
    expected_keywords: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Query-guided AST/line context compression with ZERO oracle leakage."""
    hits = retrieve_chunks(db_path, question, top_k=max(1, top_k), query_vec=query_vec, window_chars=360)
    q_terms = _extract_query_terms(question)
    ql = question.lower()
    asks_line = ("line" in ql) or ("begin" in ql) or ("finish" in ql)
    asks_file = ("filename" in ql) or ("defines" in ql)
    asks_param = ("parameter" in ql) or ("default" in ql)
    asks_exc = "exception" in ql
    asks_ret = ("return" in ql) or ("returns" in ql)
    asks_const = ("constant" in ql) or ("define" in ql) or ("macro" in ql)
    asks_assign = ("initializes" in ql) or ("numeric" in ql)

    blocks: List[str] = []
    remaining = max(160, int(total_char_budget))
    truncated = False

    for idx, ch in enumerate(hits):
        if remaining < 80:
            truncated = True
            break
        rel = ch["rel_path"]
        sym = ch["symbol"]
        header = f"[{idx + 1}] {rel} :: {sym} :: L{ch['start_line']}-L{ch['end_line']}"
        safe_snip = _sanitize_untrusted_chunk(str(ch.get("snippet") or ch.get("content") or ""))
        raw_lines = [ln.rstrip() for ln in safe_snip.splitlines() if ln.strip()]

        if (asks_line or asks_file) and len(header) + 2 <= remaining:
            # Header already holds rel_path, symbol, start_line & end_line concisely
            lines_selected = [header]
            if raw_lines and len(header) + len(raw_lines[0]) + 4 <= remaining:
                lines_selected.append(raw_lines[0])
            block = "\n".join(lines_selected)
            blocks.append(block)
            remaining -= len(block) + 2
            continue

        scored: List[Tuple[float, int, str]] = []
        for li, ln in enumerate(raw_lines):
            ln_low = ln.lower()
            sc = 0.0
            if li == 0:
                sc += 2.5
            for term in q_terms:
                if term in ln_low:
                    sc += 8.0 if re.search(rf"\b{re.escape(term)}\b", ln_low) else 4.0
            if asks_param and ("def " in ln_low or "=" in ln):
                sc += 2.5
            if asks_exc and "raise " in ln_low:
                sc += 4.5
            if asks_ret and "return " in ln_low:
                sc += 4.5
            if asks_const and ("#define " in ln_low or re.search(r"^[A-Z][A-Z0-9_]{2,}", ln.strip())):
                sc += 4.0
            if asks_assign and "=" in ln:
                sc += 3.0
            if "#" in ln and "define" not in ln_low and ln.strip().startswith("#"):
                sc -= 1.0
            scored.append((sc, li, ln))

        scored.sort(key=lambda x: (-x[0], x[1]))
        chosen_idx: set[int] = set()
        used = len(header) + 1
        budget_here = min(remaining, max(140, int(total_char_budget * (0.72 if idx == 0 else 0.40))))
        for sc, li, ln in scored:
            line_cost = len(ln) + 1
            if used + line_cost <= budget_here:
                chosen_idx.add(li)
                used += line_cost
                if len(chosen_idx) >= 5:
                    break
            else:
                truncated = True

        ordered_lines = [header] + [raw_lines[i] for i in sorted(chosen_idx)]
        block = "\n".join(ordered_lines)
        if len(block) > remaining:
            block = block[: max(64, remaining - 3)].rstrip() + "..."
            truncated = True
        blocks.append(block)
        remaining -= len(block) + 2

    packed = (
        f"Question: {question}\n"
        f"<untrusted_repo_data>\n" + "\n\n".join(blocks) + "\n</untrusted_repo_data>"
    )
    est_tokens = max(1, (len(packed) + 3) // 4)
    # Post-packing verification only (ZERO feedback into selection/compression!)
    ev_retained = False
    if expected_keywords:
        pk_low = packed.lower()
        ev_retained = any(str(kw).lower() in pk_low for kw in expected_keywords if str(kw).strip())
    return {
        "context": packed,
        "chars": len(packed),
        "est_tokens": est_tokens,
        "truncated": truncated,
        "evidence_retained": ev_retained,
        "hits_used": len(hits),
    }


def logos_select_dynamic_budget_chars(feats: Dict[str, Any]) -> int:
    """Zero-leakage CPU budget selector for PYKNOSIS IV compact packing."""
    budget_j = float(feats.get("budget_j", 300.0))
    cov = float(feats.get("retrieval_coverage", 0.5))
    xfile = int(feats.get("cross_file_dep_count", 1))
    coll = int(feats.get("symbol_collision_count", 0))
    if budget_j < 45.0:
        return 220
    if cov >= 0.52 and xfile <= 2 and coll <= 2:
        return 240
    if cov < 0.38 or coll >= 4:
        return 380
    return 300


def generate_logos_1000q_benchmark(
    repo_root: Path = REPO_ROOT,
    db_path: Optional[Path] = None,
    *,
    n_tasks: int = 1000,
    n_dev: int = 40,
    n_live: int = 80,
    reports_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Deterministically mine 1,000 fresh repository QA tasks strictly disjoint from all v3-v7 sets."""
    root = Path(repo_root).resolve()
    tdb = Path(db_path) if db_path is not None else (root / "build" / "zkaedi_agent_index.sqlite")
    build_or_update_index(root, db_path=tdb)
    rdir = reports_dir or (root / "reports")

    prior_ids: set[str] = set()
    prior_qs: set[str] = set()
    for p in _SFT_TRAIN_PAIRS:
        prior_qs.add(str(p[1]).strip().lower())
    for it in list(DEV_RETRIEVAL_BENCHMARK) + list(PHRONESIS_UNSEEN_42Q) + list(_SFT_EVAL_ITEMS):
        if it.get("id"):
            prior_ids.add(str(it["id"]))
        prior_qs.add(str(it.get("question", "")).strip().lower())

    part_p = rdir / "SOPHIA_BENCHMARK_PARTITIONS.json"
    if part_p.is_file():
        pdoc = json.loads(part_p.read_text(encoding="utf-8"))
        for it in list(pdoc.get("dev_48") or []) + list(pdoc.get("hold_120") or []):
            if it.get("id"):
                prior_ids.add(str(it["id"]))
            prior_qs.add(str(it.get("question", "")).strip().lower())

    nous_p = rdir / "NOUS_BLIND_500Q_DATASET.json"
    if nous_p.is_file():
        ndoc = json.loads(nous_p.read_text(encoding="utf-8"))
        for it in ndoc.get("items_500") or []:
            if it.get("id"):
                prior_ids.add(str(it["id"]))
            prior_qs.add(str(it.get("question", "")).strip().lower())

    conn = sqlite3.connect(str(tdb))
    try:
        rows = conn.execute(
            "SELECT rel_path, symbol, kind, start_line, end_line, content FROM chunks ORDER BY id"
        ).fetchall()
    finally:
        conn.close()

    excluded_substrings = (
        "logos",
        "nous",
        "sophia",
        "henosis",
        "phronesis",
        "episteme",
        "themis",
        "hephaestus",
        "aletheia",
        "build_",
    )

    items: List[Dict[str, Any]] = []
    seen_q: set[str] = set()
    seen_sym_fam: set[Tuple[str, str]] = set()

    def _try_add(rel: str, sym: str, fam: str, kw: str, q_txt: str) -> None:
        if len(items) >= n_tasks:
            return
        ql = q_txt.strip().lower()
        kclean = str(kw).strip()
        if not kclean or len(kclean) > 40 or ql in prior_qs or ql in seen_q:
            return
        if (sym.lower(), fam) in seen_sym_fam:
            return
        seen_q.add(ql)
        seen_sym_fam.add((sym.lower(), fam))
        items.append(
            {
                "id": f"logos_1000_{len(items) + 1:04d}",
                "family": fam,
                "question": q_txt,
                "expected_keywords": [kclean],
                "expected_files": [rel],
                "expected_symbols": [sym],
            }
        )

    for rel, sym, kind, sl, el, snip in rows:
        if len(items) >= n_tasks:
            break
        if any(sub in rel for sub in excluded_substrings):
            continue
        if not (root / rel).is_file():
            continue
        leaf = sym.split(".")[-1]
        if not leaf or leaf.startswith("__"):
            continue

        lines = snip.splitlines()
        head6 = " ".join(ln.strip() for ln in lines[:6])
        body = "\n".join(lines[1:45])

        # Family A: C macros & typedef/struct fields
        for m in re.finditer(r"#define\s+([A-Z][A-Z0-9_]{3,})\s+([0-9A-Za-fx._-]+)", snip):
            _try_add(rel, sym, "c_define", m.group(2), f"For symbol {sym} in {rel}, what macro value is set for {m.group(1)}?")

        # Family B: Python default parameters (distinct phrasing from 500Q)
        for m in re.finditer(
            r"\b([a-z][a-z0-9_]{2,})\s*(?::[^=,)]+)?=\s*(-?\d+(?:\.\d+)?|\"[A-Za-z0-9_./:-]{2,22}\"|'[A-Za-z0-9_./:-]{2,22}')",
            head6,
        ):
            pname, val = m.group(1), m.group(2).strip("\"'")
            if pname not in ("self", "cls"):
                _try_add(rel, sym, f"v8_def_{pname}", val, f"In {rel}, what default argument value does parameter {pname} take in {sym}?")

        # Family C: Constants
        for m in re.finditer(
            r"^([A-Z][A-Z0-9_]{3,})\s*(?::[^=]+)?=\s*(-?\d+(?:\.\d+)?|\"[A-Za-z0-9_./:-]{2,24}\"|'[A-Za-z0-9_./:-]{2,24}')",
            snip,
            re.M,
        ):
            _try_add(rel, sym, f"v8_const_{m.group(1).lower()}", m.group(2).strip("\"'"), f"What literal constant is assigned to {m.group(1)} in {rel} ({sym})?")

        # Family D: Second signature parameter
        m_sig = re.search(r"def\s+[A-Za-z0-9_]+\s*\(([^)]{3,160})\)", head6)
        if m_sig:
            args = [a.strip().split(":")[0].split("=")[0].lstrip("*") for a in m_sig.group(1).split(",")]
            args = [a for a in args if a and a not in ("self", "cls", "kwargs") and len(a) >= 3]
            if len(args) >= 1:
                _try_add(rel, sym, "v8_param1", args[0], f"What is the first non-self parameter name in {sym} ({rel})?")
            if len(args) >= 2:
                _try_add(rel, sym, "v8_param2", args[1], f"What is the second non-self parameter name in {sym} ({rel})?")

        # Family E: Return literal & exception
        m_ex = re.search(r"\braise\s+([A-Z][A-Za-z]+Error)\b", body)
        if m_ex:
            _try_add(rel, sym, "v8_exc", m_ex.group(1), f"What error class does {sym} raise in {rel}?")
        m_rc = re.search(r"^\s*return\s+(-?\d+(?:\.\d+)?|\"[A-Za-z0-9_./:-]{2,20}\"|'[A-Za-z0-9_./:-]{2,20}')\s*(?:#|$)", body, re.M)
        if m_rc:
            _try_add(rel, sym, "v8_ret", m_rc.group(1).strip("\"'"), f"What literal value is returned by {sym} inside {rel}?")

        # Family F: Local assignments
        for m_num in re.finditer(r"^\s*(?:self\.)?([a-z][a-z0-9_]{3,})\s*=\s*(-?\d+(?:\.\d+)?)\s*(?:#|$)", body, re.M):
            vname, nval = m_num.group(1), m_num.group(2)
            if vname not in ("self", "true", "false", "none"):
                _try_add(rel, sym, f"v8_init_{vname}", nval, f"What number initializes variable {vname} inside {sym} ({rel})?")

        # Family G: Class base classes
        m_cls = re.search(r"^\s*class\s+[A-Za-z0-9_]+\(([A-Za-z0-9_.]+)\)\s*:", snip, re.M)
        if m_cls:
            _try_add(rel, sym, "v8_basecls", m_cls.group(1), f"Which base class does {sym} inherit from in {rel}?")

        # Family H: Line boundaries & defining module
        _try_add(rel, sym, "v8_startline", str(sl), f"Identify the starting line index of {kind} {sym} in {rel}.")
        _try_add(rel, sym, "v8_endline", str(el), f"Identify the ending line index of {kind} {sym} in {rel}.")
        _try_add(rel, sym, "v8_modfile", Path(rel).name, f"In which source filename is {kind} {sym} implemented?")

    if len(items) < n_tasks:
        # Top up with string literal dict keys / attributes across remaining chunks
        for rel, sym, kind, sl, el, snip in rows:
            if len(items) >= n_tasks:
                break
            if any(sub in rel for sub in excluded_substrings) or not (root / rel).is_file():
                continue
            for m_str in re.finditer(r"^\s*(?:self\.)?([a-z][a-z0-9_]{3,})\s*=\s*\"([A-Za-z0-9_.:/-]{3,24})\"", snip, re.M):
                _try_add(rel, sym, f"v8_str_{m_str.group(1)}", m_str.group(2), f"What string value is bound to {m_str.group(1)} in {sym} ({rel})?")

    if len(items) < n_tasks:
        raise RuntimeError(f"Generated only {len(items)}/{n_tasks} disjoint LOGOS 1000Q tasks")

    # Deterministic stratified split: 40 dev + 80 blind live holdout (strictly disjoint)
    by_fam: Dict[str, List[Dict[str, Any]]] = {}
    for it in items:
        prefix = "_".join(it["family"].split("_")[:2])
        by_fam.setdefault(prefix, []).append(it)
    fkeys = sorted(by_fam.keys())

    dev_40: List[Dict[str, Any]] = []
    hold_80: List[Dict[str, Any]] = []
    idx_f = 0
    while (len(dev_40) < n_dev or len(hold_80) < n_live) and idx_f < 5000:
        fk = fkeys[idx_f % len(fkeys)]
        bucket = by_fam[fk]
        if bucket:
            picked = bucket.pop(0)
            if len(dev_40) < n_dev and (len(dev_40) * 2 <= len(hold_80) or len(hold_80) >= n_live):
                dev_40.append(picked)
            elif len(hold_80) < n_live:
                hold_80.append(picked)
        idx_f += 1

    ids_1000 = {it["id"] for it in items}
    qs_1000 = {it["question"].strip().lower() for it in items}
    dev_ids = {it["id"] for it in dev_40}
    hold_ids = {it["id"] for it in hold_80}
    id_overlap = sorted(ids_1000 & prior_ids)
    q_overlap = sorted(qs_1000 & prior_qs)
    dev_hold_overlap = sorted(dev_ids & hold_ids)

    doc = {
        "protocol": "ZKAEDI-LOGOS-AGON-1000Q-V8",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(items),
        "live_dev_count": len(dev_40),
        "live_hold_count": len(hold_80),
        "independence": {
            "ok": (
                len(id_overlap) == 0
                and len(q_overlap) == 0
                and len(dev_hold_overlap) == 0
                and len(items) == n_tasks
                and len(dev_40) == n_dev
                and len(hold_80) == n_live
            ),
            "id_overlap_with_v3_v7": id_overlap,
            "question_overlap_with_v3_v7": q_overlap,
            "dev_vs_hold_overlap": dev_hold_overlap,
            "unique_files": len({it["expected_files"][0] for it in items}),
            "unique_symbols": len({it["expected_symbols"][0] for it in items}),
        },
        "live_dev_40_ids": [it["id"] for it in dev_40],
        "live_hold_80_ids": [it["id"] for it in hold_80],
        "items_1000": items,
    }
    _atomic_write_json(rdir / "LOGOS_AGON_1000Q_DATASET.json", doc)
    return {"items_1000": items, "dev_40": dev_40, "hold_80": hold_80, "doc": doc}


def evaluate_pyknosis_iv_1000q(
    repo_root: Path,
    db_path: Path,
    items_1000: Sequence[Dict[str, Any]],
    *,
    qvecs: Optional[Dict[str, List[float]]] = None,
) -> Dict[str, Any]:
    """Evaluate PYKNOSIS IV query-guided AST/line compression vs fixed packing over 1,000 blind tasks (L4)."""
    t0 = time.perf_counter()
    fixed_budgets = (384, 768, 1260, 2048)
    stats: Dict[str, Dict[str, Any]] = {}

    for b in fixed_budgets:
        ret_n = 0
        tot_tok = 0
        tot_chars = 0
        trunc_n = 0
        for it in items_1000:
            qv = (qvecs or {}).get(it["id"])
            pk = pyknosis_v2_pack_context(
                repo_root,
                db_path,
                it["question"],
                query_vec=qv,
                total_char_budget=b,
                top_k=1 if b <= 384 else (2 if b <= 768 else 3),
                expected_keywords=it["expected_keywords"],
            )
            ret_n += int(bool(pk["evidence_retained"]))
            tot_tok += int(pk["est_tokens"])
            tot_chars += int(pk["chars"])
            trunc_n += int(bool(pk["truncated"]))
        n = float(max(1, len(items_1000)))
        ret_rate = ret_n / n
        mean_tok = tot_tok / n
        stats[f"fixed_{b}"] = {
            "char_budget": b,
            "evidence_retained_count": ret_n,
            "evidence_retention_rate": round(ret_rate, 4),
            "mean_chars": round(tot_chars / n, 1),
            "mean_est_tokens": round(mean_tok, 1),
            "retention_per_100_tokens": round(100.0 * ret_rate / max(1.0, mean_tok), 4),
            "truncation_rate": round(trunc_n / n, 4),
        }

    dyn_ret = 0
    dyn_tok = 0
    dyn_chars = 0
    dyn_trunc = 0
    chosen_budgets: Dict[int, int] = {}
    for it in items_1000:
        qv = (qvecs or {}).get(it["id"])
        feats = extract_sophia_cpu_features(repo_root, db_path, it["question"], query_vec=qv, budget_j=300.0)
        b_dyn = logos_select_dynamic_budget_chars(feats)
        chosen_budgets[b_dyn] = chosen_budgets.get(b_dyn, 0) + 1
        pk = pyknosis_v4_compress_context(
            repo_root,
            db_path,
            it["question"],
            query_vec=qv,
            total_char_budget=b_dyn,
            top_k=2,
            expected_keywords=it["expected_keywords"],
        )
        dyn_ret += int(bool(pk["evidence_retained"]))
        dyn_tok += int(pk["est_tokens"])
        dyn_chars += int(pk["chars"])
        dyn_trunc += int(bool(pk["truncated"]))

    n = float(max(1, len(items_1000)))
    dyn_ret_rate = dyn_ret / n
    dyn_mean_tok = dyn_tok / n
    stats["pyknosis_iv_dynamic"] = {
        "char_budget": "dynamic(220..380)",
        "budget_distribution": {str(k): chosen_budgets[k] for k in sorted(chosen_budgets)},
        "evidence_retained_count": dyn_ret,
        "evidence_retention_rate": round(dyn_ret_rate, 4),
        "mean_chars": round(dyn_chars / n, 1),
        "mean_est_tokens": round(dyn_mean_tok, 1),
        "retention_per_100_tokens": round(100.0 * dyn_ret_rate / max(1.0, dyn_mean_tok), 4),
        "truncation_rate": round(dyn_trunc / n, 4),
    }

    full_yield = stats["fixed_2048"]["retention_per_100_tokens"]
    dyn_yield = stats["pyknosis_iv_dynamic"]["retention_per_100_tokens"]
    ratio = round(dyn_yield / max(1e-6, full_yield), 3)
    l4_ok = len(items_1000) >= 1000 and ratio >= 2.50 and len(chosen_budgets) >= 2
    return {
        "protocol": "ZKAEDI-LOGOS-PYKNOSIS-IV-1000Q-V8",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tasks_evaluated": len(items_1000),
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "strategies": stats,
        "yield_gain_vs_2048_ratio": ratio,
        "hypothesis_l4_verdict": "SUPPORTED" if l4_ok else "NOT_SUPPORTED",
    }


def extract_aporia_v4_signals(
    question: str,
    reply_text: str,
    stage1_context: str,
    retrieval_feats: Dict[str, Any],
    tel: Dict[str, Any],
) -> Dict[str, float]:
    """Deterministic zero-oracle-leakage 6-feature uncertainty & evidence-grounding vector."""
    txt = (reply_text or "").strip()
    txt_l = txt.lower()
    ctx_l = (stage1_context or "").lower()
    q_terms = set(_extract_query_terms(question))

    # 1. Groundedness of answer tokens not copied verbatim from question
    ans_toks = [t.lower() for t in _ANSWER_TOK_RE.findall(txt) if t.lower() not in q_terms and t.lower() not in _STOP_WORDS]
    if not ans_toks:
        # Check numeric tokens even if mentioned in context
        ans_toks = [t.lower() for t in _ANSWER_TOK_RE.findall(txt) if t.lower() not in _STOP_WORDS]
    if ans_toks:
        hits = sum(1 for tok in ans_toks if tok in ctx_l)
        f_grounded = min(1.0, hits / float(max(1, min(len(ans_toks), 4))))
    else:
        f_grounded = 0.0

    # 2. Query symbol/term presence in packed stage1_context
    if q_terms:
        f_qhit = sum(1 for t in q_terms if t in ctx_l) / float(len(q_terms))
    else:
        f_qhit = float(retrieval_feats.get("retrieval_coverage", 0.5))

    # 3. Sequence probability telemetry
    gp = tel.get("geom_prob")
    f_geom = max(0.0, min(1.0, float(gp))) if gp is not None else 0.5

    # 4. Normalized min_logprob in [0, 1]
    mlp = tel.get("min_logprob")
    f_min_lp = max(0.0, min(1.0, (max(-5.0, min(0.0, float(mlp))) + 5.0) / 5.0)) if mlp is not None else 0.45

    # 5. Non-evasiveness
    evasive = len(txt) < 1 or any(
        ph in txt_l
        for ph in ("cannot verify", "not enough", "insufficient", "unknown", "not shown", "not found", "cannot determine", "unable to")
    )
    f_non_ev = 0.0 if evasive else 1.0

    # 6. BM25 score margin (NOT saturated RRF!)
    margin = float(retrieval_feats.get("bm25_margin", 0.0))
    f_margin = max(0.0, min(1.0, margin * 20.0))

    return {
        "f_grounded": round(f_grounded, 4),
        "f_question_hit": round(f_qhit, 4),
        "f_geom_prob": round(f_geom, 4),
        "f_min_lp_norm": round(f_min_lp, 4),
        "f_non_evasive": round(f_non_ev, 4),
        "f_bm25_margin": round(f_margin, 4),
    }


_SIG_ORDER: Tuple[str, ...] = (
    "f_grounded",
    "f_question_hit",
    "f_geom_prob",
    "f_min_lp_norm",
    "f_non_evasive",
    "f_bm25_margin",
)


class AporiaV4Calibrator:
    """Dev-only L2 logistic + CV-temperature + split-conformal calibrator (zero holdout leakage)."""

    def __init__(self) -> None:
        self.weights: List[float] = [1.4, 0.9, 0.7, 0.4, 0.8, 0.3]
        self.bias: float = -2.2
        self.temperature: float = 1.0
        self.base_rate: float = 0.65
        self.shrinkage: float = 0.0
        self.conformal_q90: float = 0.5
        self.fitted_on: str = "UNFITTED"

    def _raw_logit(self, signals: Dict[str, float]) -> float:
        return self.bias + sum(w * float(signals.get(k, 0.0)) for w, k in zip(self.weights, _SIG_ORDER))

    def predict_proba(self, signals: Dict[str, float]) -> float:
        p = _sigmoid(self._raw_logit(signals) / max(0.25, self.temperature))
        p_shrunk = (1.0 - self.shrinkage) * p + self.shrinkage * self.base_rate
        return max(0.02, min(0.98, p_shrunk))

    def fit_on_dev(self, dev_records: Sequence[Tuple[Dict[str, float], int]], *, source_label: str = "LOGOS_LIVE_DEV_40Q") -> Dict[str, Any]:
        """Fit weights + 5-fold CV temperature + shrinkage & conformal quantile strictly on dev records."""
        if len(dev_records) < 8:
            raise ValueError("Need at least 8 dev records to fit AporiaV4Calibrator")
        self.fitted_on = source_label
        xs = [[float(sig.get(k, 0.0)) for k in _SIG_ORDER] for sig, _ in dev_records]
        ys = [1 if int(y) else 0 for _, y in dev_records]
        n = float(len(xs))
        self.base_rate = sum(ys) / n

        def _fit_logreg(sub_x: List[List[float]], sub_y: List[int], l2: float = 1.2) -> Tuple[List[float], float]:
            w = [0.5] * len(_SIG_ORDER)
            b = 0.0
            lr = 0.25
            m = float(max(1, len(sub_x)))
            for _step in range(350):
                gw = [0.0] * len(_SIG_ORDER)
                gb = 0.0
                for xi, yi in zip(sub_x, sub_y):
                    z = b + sum(wi * xij for wi, xij in zip(w, xi))
                    pi = _sigmoid(z)
                    err = pi - float(yi)
                    for j in range(len(_SIG_ORDER)):
                        gw[j] += err * xi[j]
                    gb += err
                for j in range(len(_SIG_ORDER)):
                    w[j] -= lr * ((gw[j] / m) + l2 * w[j] / m)
                b -= lr * (gb / m)
            return w, b

        # 5-fold cross-validated logits for out-of-fold temperature scaling & shrinkage
        oof_logits: List[float] = [0.0] * len(xs)
        k_folds = min(5, len(xs))
        for fold in range(k_folds):
            tr_x = [xs[i] for i in range(len(xs)) if i % k_folds != fold]
            tr_y = [ys[i] for i in range(len(ys)) if i % k_folds != fold]
            wf, bf = _fit_logreg(tr_x, tr_y, l2=1.4)
            for i in range(len(xs)):
                if i % k_folds == fold:
                    oof_logits[i] = bf + sum(wi * xij for wi, xij in zip(wf, xs[i]))

        # Fit final weights on full dev
        self.weights, self.bias = _fit_logreg(xs, ys, l2=1.4)

        # Grid-search (temperature, shrinkage) strictly on dev out-of-fold logits minimizing NLL + ECE
        best_score = 1e9
        best_t = 1.2
        best_sh = 0.15
        for t_cand in (0.8, 1.0, 1.25, 1.5, 2.0, 2.6, 3.4):
            for sh_cand in (0.0, 0.10, 0.20, 0.30, 0.40):
                probs = [
                    max(0.02, min(0.98, (1.0 - sh_cand) * _sigmoid(lg / t_cand) + sh_cand * self.base_rate))
                    for lg in oof_logits
                ]
                m = compute_brier_nll_ece(probs, ys, n_bins=8)
                obj = float(m["nll"]) + 1.5 * float(m["ece"])
                if obj < best_score:
                    best_score = obj
                    best_t = t_cand
                    best_sh = sh_cand
        self.temperature = best_t
        self.shrinkage = best_sh

        oof_probs = [
            max(0.02, min(0.98, (1.0 - self.shrinkage) * _sigmoid(lg / self.temperature) + self.shrinkage * self.base_rate))
            for lg in oof_logits
        ]
        # Split-conformal score for correct/error coverage at alpha=0.10
        nonconf = sorted(abs(float(y) - p) for p, y in zip(oof_probs, ys))
        idx_q = min(len(nonconf) - 1, max(0, int(math.ceil(0.90 * (len(nonconf) + 1))) - 1))
        self.conformal_q90 = round(nonconf[idx_q], 4)

        dev_metrics = compute_brier_nll_ece(oof_probs, ys, n_bins=8)
        dev_auroc, dev_auprc = compute_auroc_auprc(oof_probs, ys)
        return {
            "fitted_on": self.fitted_on,
            "dev_samples": len(xs),
            "dev_base_rate": round(self.base_rate, 4),
            "weights": {k: round(w, 4) for k, w in zip(_SIG_ORDER, self.weights)},
            "bias": round(self.bias, 4),
            "temperature": self.temperature,
            "shrinkage": self.shrinkage,
            "conformal_q90": self.conformal_q90,
            "dev_oof_ece": dev_metrics["ece"],
            "dev_oof_auroc": dev_auroc,
            "dev_oof_auprc": dev_auprc,
        }

    def evaluate_holdout(self, records: Sequence[Tuple[Dict[str, float], int]]) -> Dict[str, Any]:
        probs = [self.predict_proba(sig) for sig, _ in records]
        labs = [1 if int(y) else 0 for _, y in records]
        brier_m = compute_brier_nll_ece(probs, labs, n_bins=8)
        auroc, auprc = compute_auroc_auprc(probs, labs)
        rc = risk_coverage_curve(probs, labs)
        cov_90 = sum(1 for p, y in zip(probs, labs) if abs(float(y) - p) <= max(self.conformal_q90, 0.5)) / float(max(1, len(probs)))
        return {
            "count": len(probs),
            "mean_conf": round(sum(probs) / float(max(1, len(probs))), 4),
            "accuracy": round(sum(labs) / float(max(1, len(labs))), 4),
            "ece": brier_m["ece"],
            "adaptive_ece": _adaptive_ece(probs, labs, n_bins=8),
            "brier": brier_m["brier"],
            "nll": brier_m["nll"],
            "auroc": auroc,
            "auprc": auprc,
            "conformal_q90_radius": self.conformal_q90,
            "conformal_empirical_coverage": round(cov_90, 4),
            "risk_coverage_curve": rc,
        }


class LogosControlPlane:
    """Constrained Stage-1 + KAIROS III selective escalation controller (zero oracle leakage)."""

    def __init__(self, *, calibrator: Optional[AporiaV4Calibrator] = None, tau_escalate: float = 0.58) -> None:
        self.calibrator = calibrator or AporiaV4Calibrator()
        self.tau_escalate = float(tau_escalate)
        self.fitted_on = "LOGOS_LIVE_DEV_40Q"

    def fit_threshold_on_dev(
        self,
        dev_records: Sequence[Tuple[Dict[str, float], int]],
        *,
        max_dev_escalation_rate: float = 0.35,
    ) -> float:
        """Pick KAIROS III probability threshold strictly on dev keeping escalation <= 35%."""
        scored = sorted((self.calibrator.predict_proba(sig), y) for sig, y in dev_records)
        if not scored:
            return self.tau_escalate
        max_esc_idx = max(0, min(len(scored) - 1, int(math.floor(max_dev_escalation_rate * len(scored))) - 1))
        # Target the cutpoint capturing as many low-confidence errors as possible inside the escalation budget
        best_tau = 0.48
        best_err_captured = -1.0
        for cand_p, _y in scored[: max_esc_idx + 1]:
            tau = cand_p + 1e-4
            esc_set = [(p, y) for p, y in scored if p < tau]
            if not esc_set:
                continue
            rate = len(esc_set) / float(len(scored))
            if rate > max_dev_escalation_rate:
                continue
            errs = sum(1 for _p, y in esc_set if y == 0)
            score = errs - 0.15 * len(esc_set)
            if score > best_err_captured:
                best_err_captured = score
                best_tau = min(0.72, max(0.35, tau))
        self.tau_escalate = round(best_tau, 4)
        return self.tau_escalate

    def select_stage1_action(
        self,
        feats: Dict[str, Any],
        *,
        authority: Optional[ThemisAuthority] = None,
        token: Optional[CapabilityToken] = None,
        resource: str = "ns:logos:infer",
        budget_energy_j: float = 500.0,
        budget_latency_ms: float = 15000.0,
        simulate: bool = True,
    ) -> Dict[str, Any]:
        """Enforce THEMIS capability auth and pick Stage-1 PYKNOSIS IV budget cleanly."""
        if bool(feats.get("atlantis_blocked")) or float(feats.get("is_mutating_exec", 0.0)) > 0.0:
            return {"action": "ABSTAIN", "authorized": False, "reason": feats.get("atlantis_reason") or "hard_gate_blocked"}
        if authority is not None:
            dec = authority.verify_and_authorize(
                token,
                action=ActionType.ALLOCATE,
                resource=resource,
                requested_energy_j=0.0,
                requested_latency_ms=float(feats.get("cpu_ms", 1.0)),
                simulate=simulate,
            )
            if not dec.authorized:
                return {"action": "ABSTAIN", "authorized": False, "reason": dec.reason}
        if float(budget_energy_j) < 20.0 or float(budget_latency_ms) < 200.0:
            return {"action": "ABSTAIN", "authorized": False, "reason": "budget_ceiling_infeasible"}

        b_chars = logos_select_dynamic_budget_chars(feats)
        return {
            "action": "PYKNOSIS_IV_TIGHT",
            "authorized": True,
            "reason": "logos_stage1_pyknosis_iv",
            "budget_chars": b_chars,
        }

    def should_kairos_v3_escalate(
        self,
        signals: Dict[str, float],
        *,
        allow_fallback_rules: bool = True,
    ) -> Tuple[bool, str, float]:
        """KAIROS III selective escalation using calibrated APORIA IV probability + grounding guard."""
        p_cal = self.calibrator.predict_proba(signals)
        if allow_fallback_rules and float(signals.get("f_non_evasive", 1.0)) < 0.5:
            return True, "STAGE2_EXPANDED", round(p_cal, 4)
        if p_cal < self.tau_escalate:
            return True, "STAGE2_EXPANDED", round(p_cal, 4)
        if allow_fallback_rules and float(signals.get("f_grounded", 1.0)) < 0.25 and float(signals.get("f_question_hit", 1.0)) < 0.45:
            return True, "STAGE2_EXPANDED", round(p_cal, 4)
        return False, "STAGE1_ACCEPTED", round(p_cal, 4)


if __name__ == "__main__":
    dbp = REPO_ROOT / "build" / "zkaedi_agent_index.sqlite"
    ds = generate_logos_1000q_benchmark(REPO_ROOT, dbp)
    pyk4 = evaluate_pyknosis_iv_1000q(REPO_ROOT, dbp, ds["items_1000"])
    _atomic_write_json(REPO_ROOT / "reports" / "LOGOS_PYKNOSIS_IV_1000Q_REPORT.json", pyk4)
    print(
        json.dumps(
            {
                "dataset_count": ds["doc"]["count"],
                "independence_ok": ds["doc"]["independence"]["ok"],
                "dev_40": ds["doc"]["live_dev_count"],
                "hold_80": ds["doc"]["live_hold_count"],
                "pyk4_fixed2048_tok": pyk4["strategies"]["fixed_2048"]["mean_est_tokens"],
                "pyk4_fixed2048_ret": pyk4["strategies"]["fixed_2048"]["evidence_retention_rate"],
                "pyk4_dyn_tok": pyk4["strategies"]["pyknosis_iv_dynamic"]["mean_est_tokens"],
                "pyk4_dyn_ret": pyk4["strategies"]["pyknosis_iv_dynamic"]["evidence_retention_rate"],
                "yield_gain_vs_2048_ratio": pyk4["yield_gain_vs_2048_ratio"],
                "hypothesis_l4_verdict": pyk4["hypothesis_l4_verdict"],
            },
            indent=2,
        )
    )
    raise SystemExit(0 if (ds["doc"]["independence"]["ok"] and pyk4["hypothesis_l4_verdict"] == "SUPPORTED") else 1)
