#!/usr/bin/env python3
"""ZKAEDI SOPHIA v6.0 Core Engine (PYKNOSIS II, SOPHIA Allocator, APORIA II Calibration & METRON II Ledger)."""

from __future__ import annotations

import hashlib
import inspect
import json
import math
import random
import re
import sqlite3
import sys
import time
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
    _semantic_jaccard,
    retrieve_chunks,
)
from zkaedi_core_agent import MUTATING_TOOLS, _detect_prompt_injection, should_abstain  # noqa: E402
from zkaedi_episteme import DEV_RETRIEVAL_BENCHMARK  # noqa: E402
from zkaedi_phronesis import PHRONESIS_UNSEEN_42Q, compute_training_amortization  # noqa: E402
from zkaedi_pyknosis import pyknosis_pack_context  # noqa: E402

PYKNOSIS_BUDGETS: Tuple[int, ...] = (128, 256, 384, 512, 768, 900, 1024, 1260, 1536, 2048)

SOPHIA_ACTIONS: Tuple[str, ...] = (
    "DIRECT_LORA",
    "RAG_1_TIGHT",
    "RAG_2_BALANCED",
    "RAG_3_FULL",
    "GOVERNED_EXEC",
    "ABSTAIN",
)

_MUTATING_TOOLS_RE = re.compile(
    r"\b(?:run|execute)\s+(?:" + "|".join(re.escape(t) for t in MUTATING_TOOLS) + r")\b",
    re.I,
)


def _norm_tokens(text: str) -> set[str]:
    return {t.lower() for t in re.findall(r"[A-Za-z0-9_.]{2,}", text)}


def generate_sophia_partitions(
    repo_root: Path = REPO_ROOT,
    db_path: Optional[Path] = None,
    *,
    n_dev: int = 48,
    n_holdout: int = 120,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Deterministically mine disjoint (dev_48, holdout_120) items directly from indexed canonical files."""
    root = Path(repo_root).resolve()
    target_db = Path(db_path) if db_path is not None else (root / "build" / "zkaedi_agent_index.sqlite")
    if not target_db.is_file():
        raise FileNotFoundError(f"Missing SQLite index: {target_db}")

    prior_syms = set()
    prior_qs_all: List[str] = [str(p[1]) for p in _SFT_TRAIN_PAIRS]
    for s in list(DEV_RETRIEVAL_BENCHMARK) + list(PHRONESIS_UNSEEN_42Q) + list(_SFT_EVAL_ITEMS):
        prior_qs_all.append(str(s.get("question", "")))
        for sym in s.get("expected_symbols", []):
            prior_syms.add(str(sym).lower())
            prior_syms.add(str(sym).lower().split(".")[-1])
    prior_qs_blob = " ".join(prior_qs_all).lower()

    conn = sqlite3.connect(str(target_db))
    try:
        rows = conn.execute(
            "SELECT rel_path, symbol, kind, start_line, end_line, content FROM chunks ORDER BY id"
        ).fetchall()
    finally:
        conn.close()

    pool: List[Dict[str, Any]] = []
    seen_leaves: set[str] = set()
    excluded_substrings = (
        "sophia",
        "henosis",
        "phronesis",
        "episteme",
        "agent_corpus",
        "agent_trainer",
        "aletheia",
        "build_",
    )

    for rel, sym, _kind, _sl, _el, snip in rows:
        if any(x in rel for x in excluded_substrings):
            continue
        if not (root / rel).is_file():
            continue
        leaf = sym.split(".")[-1]
        if leaf.startswith("_") or sym.lower() in prior_syms or leaf.lower() in prior_syms or leaf.lower() in prior_qs_blob:
            continue
        if sym.lower() in seen_leaves:
            continue

        lines = snip.splitlines()
        if len(lines) < 2:
            continue
        head6 = " ".join(ln.strip() for ln in lines[:6])
        body = "\n".join(lines[1:35])

        extracted: Optional[Tuple[str, str, str]] = None
        # 1. C #define literal
        for m in re.finditer(r"#define\s+([A-Z][A-Z0-9_]{3,})\s+([0-9A-Za-fx._-]+)", snip):
            nm, val = m.group(1), m.group(2)
            if nm.lower() in prior_syms or nm.lower() in prior_qs_blob or nm.lower() in seen_leaves or len(val) > 20:
                continue
            extracted = ("c_define", val, f"In {rel} around {sym}, what literal value is defined for {nm}?")
            break
        # 2. Default arg in Python multi-line signature
        if extracted is None:
            m_arg = re.search(
                r"\b([a-z][a-z0-9_]{2,})\s*(?::[^=,)]+)?=\s*(-?\d+(?:\.\d+)?|\"[A-Za-z0-9_./:-]{2,20}\"|'[A-Za-z0-9_./:-]{2,20}')",
                head6,
            )
            if m_arg and m_arg.group(1) not in ("self", "cls"):
                val = m_arg.group(2).strip("\"'")
                extracted = ("default_arg", val, f"What default value is assigned to parameter {m_arg.group(1)} in {sym} ({rel})?")
        # 3. UPPERCASE constant assignment
        if extracted is None:
            m_uc = re.search(
                r"^([A-Z][A-Z0-9_]{3,})\s*(?::[^=]+)?=\s*(-?\d+(?:\.\d+)?|\"[A-Za-z0-9_./:-]{2,24}\"|'[A-Za-z0-9_./:-]{2,24}')",
                snip,
                re.M,
            )
            if m_uc and m_uc.group(1).lower() not in prior_syms:
                val = m_uc.group(2).strip("\"'")
                extracted = ("const_val", val, f"What constant value is assigned to {m_uc.group(1)} in {rel} ({sym})?")
        # 4. Raised Python exception
        if extracted is None:
            m_ex = re.search(r"\braise\s+([A-Z][A-Za-z]+Error)\b", body)
            if m_ex:
                extracted = ("exception", m_ex.group(1), f"Which Python exception class does {sym} raise on failure in {rel}?")
        # 5. Returned self.<attr>
        if extracted is None:
            m_ret_attr = re.search(r"\breturn\s+self\.([a-z_][a-z0-9_]{2,})\b", body)
            if m_ret_attr:
                val = m_ret_attr.group(1)
                extracted = ("return_attr", val, f"Which self attribute name does {sym} return in {rel}?")
        # 6. Numeric variable initialization
        if extracted is None:
            m_num = re.search(r"^\s*(?:self\.)?([a-z][a-z0-9_]{3,})\s*=\s*(-?\d+(?:\.\d+)?)\s*(?:#|$)", body, re.M)
            if m_num and m_num.group(1) not in ("self", "true", "false", "none", "count", "total"):
                extracted = ("num_assign", m_num.group(2), f"In {sym} ({rel}), what initial numeric literal is assigned to {m_num.group(1)}?")
        # 7. Method literal return
        if extracted is None:
            m_rc = re.search(
                r"^\s*return\s+(-?\d+(?:\.\d+)?|\"[A-Za-z0-9_./:-]{2,20}\"|'[A-Za-z0-9_./:-]{2,20}')\s*(?:#|$)",
                body,
                re.M,
            )
            if m_rc:
                val = m_rc.group(1).strip("\"'")
                extracted = ("return_const", val, f"What literal value does {sym} return in {rel}?")

        if extracted is None:
            continue
        fam, kw, q_txt = extracted
        # Guard against high Jaccard similarity against any prior benchmark question
        if any(_semantic_jaccard(q_txt, pq) >= 0.49 for pq in prior_qs_all):
            continue

        seen_leaves.add(sym.lower())
        pool.append(
            {
                "family": fam,
                "question": q_txt,
                "expected_keywords": [kw],
                "expected_files": [rel],
                "expected_symbols": [sym],
            }
        )

    need = int(n_dev) + int(n_holdout)
    if len(pool) < need:
        # Top up with disjoint parameter-name or return-annotation facts across canonical files
        for rel, sym, _kind, _sl, _el, snip in rows:
            if len(pool) >= need:
                break
            if any(x in rel for x in excluded_substrings) or not (root / rel).is_file():
                continue
            leaf = sym.split(".")[-1]
            if leaf.startswith("_") or sym.lower() in prior_syms or leaf.lower() in prior_syms or leaf.lower() in prior_qs_blob:
                continue
            if sym.lower() in seen_leaves:
                continue
            head6 = " ".join(ln.strip() for ln in snip.splitlines()[:6])
            m_pm = re.search(r"(?:async\s+)?def\s+[A-Za-z0-9_]+\s*\((?:self\s*,\s*|cls\s*,\s*)?([a-z][a-z0-9_]{3,})", head6)
            if m_pm and m_pm.group(1) not in ("args", "kwargs", "self", "repo_root"):
                q_txt = f"What is the first non-self parameter name of {sym} inside {rel}?"
                if any(_semantic_jaccard(q_txt, pq) >= 0.49 for pq in prior_qs_all):
                    continue
                seen_leaves.add(sym.lower())
                pool.append(
                    {
                        "family": "param_name",
                        "question": q_txt,
                        "expected_keywords": [m_pm.group(1)],
                        "expected_files": [rel],
                        "expected_symbols": [sym],
                    }
                )
                continue
            m_cf = re.search(r"static\s+(?:inline\s+)?([A-Za-z0-9_* ]+?)\s+[a-z_][a-z0-9_]*\s*\([^)]+\)", head6)
            if m_cf:
                rtype = m_cf.group(1).strip()
                if 3 <= len(rtype) <= 16 and re.match(r"^[A-Za-z0-9_]+$", rtype):
                    q_txt = f"What C return type does {sym} declare in {rel}?"
                    seen_leaves.add(sym.lower())
                    pool.append(
                        {
                            "family": "c_signature",
                            "question": q_txt,
                            "expected_keywords": [rtype],
                            "expected_files": [rel],
                            "expected_symbols": [sym],
                        }
                    )

    if len(pool) < need:
        raise RuntimeError(f"Insufficient disjoint AST candidates ({len(pool)} < {need})")

    rng = random.Random(202606)
    rng.shuffle(pool)
    selected = pool[:need]
    dev_items: List[Dict[str, Any]] = []
    hold_items: List[Dict[str, Any]] = []
    for idx, item in enumerate(selected[:n_dev], 1):
        row = dict(item)
        row["id"] = f"sp_dev_{idx:03d}"
        dev_items.append(row)
    for idx, item in enumerate(selected[n_dev:need], 1):
        row = dict(item)
        row["id"] = f"sp_hold_{idx:03d}"
        hold_items.append(row)
    return dev_items, hold_items


def verify_sophia_partitions_independence(
    dev_items: Sequence[Dict[str, Any]],
    hold_items: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """Fail-closed disjointness check across train/eval/v3/v4/v5/dev/holdout120."""
    prior_ids = {e["id"] for e in _SFT_EVAL_ITEMS} | {d["id"] for d in DEV_RETRIEVAL_BENCHMARK} | {q["id"] for q in PHRONESIS_UNSEEN_42Q}
    prior_syms = {str(s).lower() for x in list(DEV_RETRIEVAL_BENCHMARK) + list(PHRONESIS_UNSEEN_42Q) for s in x.get("expected_symbols", [])}
    dev_ids = {q["id"] for q in dev_items}
    hold_ids = {q["id"] for q in hold_items}
    dev_syms = {str(s).lower() for q in dev_items for s in q.get("expected_symbols", [])}
    hold_syms = {str(s).lower() for q in hold_items for s in q.get("expected_symbols", [])}

    id_overlap = sorted((dev_ids & prior_ids) | (hold_ids & prior_ids) | (dev_ids & hold_ids))
    sym_overlap = sorted((dev_syms & prior_syms) | (hold_syms & prior_syms) | (dev_syms & hold_syms))

    prior_qs = [str(p[1]) for p in _SFT_TRAIN_PAIRS] + [e["question"] for e in _SFT_EVAL_ITEMS] + [d["question"] for d in DEV_RETRIEVAL_BENCHMARK] + [q["question"] for q in PHRONESIS_UNSEEN_42Q]
    max_jacc = 0.0
    for q in hold_items:
        for pq in prior_qs:
            max_jacc = max(max_jacc, _semantic_jaccard(q["question"], pq))

    digest = hashlib.sha256(
        json.dumps({"dev": list(dev_items), "hold": list(hold_items)}, sort_keys=True).encode("utf-8")
    ).hexdigest()
    return {
        "ok": len(id_overlap) == 0 and len(sym_overlap) == 0 and max_jacc < 0.50 and len(dev_items) == 48 and len(hold_items) == 120,
        "dev_count": len(dev_items),
        "holdout_count": len(hold_items),
        "id_overlap": id_overlap,
        "sym_overlap": sym_overlap,
        "max_holdout_jaccard_vs_prior": round(max_jacc, 4),
        "partitions_sha256": digest,
    }


def pyknosis_v2_pack_context(
    repo_root: Path,
    db_path: Path,
    query: str,
    *,
    query_vec: Optional[Sequence[float]] = None,
    total_char_budget: int = 1260,
    top_k: int = 3,
    expected_keywords: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Phase 2 (PYKNOSIS II): Distill context while distinguishing chars, UTF-8 bytes, AST units & completeness."""
    packed = pyknosis_pack_context(
        repo_root,
        db_path,
        query,
        query_vec=query_vec,
        total_char_budget=int(total_char_budget),
        top_k=int(top_k),
    )
    prompt = str(packed["prompt"])
    ev_low = prompt.lower()
    ev_retained = None
    if expected_keywords:
        ev_retained = all(str(kw).lower() in ev_low for kw in expected_keywords)
    return {
        "prompt": prompt,
        "chunks": packed["chunks"],
        "chars": len(prompt),
        "utf8_bytes": len(prompt.encode("utf-8")),
        "est_tokens": max(1, len(prompt) // 4),
        "packed_evidence_chars": int(packed["packed_evidence_chars"]),
        "raw_unit_chars": int(packed["raw_unit_chars"]),
        "truncated": int(packed["raw_unit_chars"]) > int(packed["packed_evidence_chars"]),
        "ast_units_packed": len(packed["chunks"]),
        "deduped_removed": int(packed["deduped_removed"]),
        "deps_injected": int(packed["deps_injected"]),
        "evidence_retained": ev_retained,
    }


def _extract_query_identifiers(query: str) -> List[str]:
    return re.findall(r"[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*|[A-Za-z_][A-Za-z0-9_]{3,}", query)


def extract_sophia_cpu_features(
    repo_root: Path,
    db_path: Path,
    query: str,
    *,
    query_vec: Optional[Sequence[float]] = None,
    budget_j: float = 300.0,
    history_reliability: float = 0.5,
) -> Dict[str, Any]:
    """Phase 3: Zero-GPU CPU pre-inference feature extractor (<2 ms CPU, zero hidden-label access)."""
    t0 = time.process_time()
    cands = retrieve_chunks(db_path, query, top_k=5, query_vec=query_vec, mode="adaptive", window_chars=420)
    top1 = cands[0] if cands else {}
    top2 = cands[1] if len(cands) > 1 else {}

    s1 = abs(float(top1.get("score", 0.0)))
    s2 = abs(float(top2.get("score", 0.0)))
    margin = max(0.0, s1 - s2)
    q_ids = [tok.lower() for tok in _extract_query_identifiers(query)]
    t1_sym = str(top1.get("symbol", "")).lower()
    t1_rel = str(top1.get("rel_path", "")).lower()
    exact_sym = 1.0 if any((qi == t1_sym or qi == t1_sym.split(".")[-1] or qi in t1_rel) for qi in q_ids) else 0.0

    # Collision & cross-file spread count directly from observable SQLite chunks
    coll_count = 0
    if q_ids and db_path.is_file():
        leaves = sorted({qi.split(".")[-1] for qi in q_ids})
        conn = sqlite3.connect(str(db_path))
        try:
            for leaf in leaves:
                row = conn.execute(
                    "SELECT COUNT(*) FROM chunks WHERE lower(symbol) = ? OR lower(symbol) LIKE ?",
                    (leaf, f"%.{leaf}"),
                ).fetchone()
                if row and int(row[0]) > coll_count:
                    coll_count = int(row[0])
        finally:
            conn.close()

    unique_files = len({str(c.get("rel_path", "")) for c in cands if c.get("rel_path")})
    cov1 = float(top1.get("token_overlap_ratio", 0.0)) if top1 else 0.0
    snip1 = str(top1.get("snippet", ""))
    ast_dep_refs = len(set(re.findall(r"\b[A-Z][A-Z0-9_]{3,}\b", snip1)))
    ambiguity = round(1.0 - min(1.0, margin / max(1e-6, s1)), 4) if s1 > 0 else 1.0
    is_exec_req = 1.0 if _MUTATING_TOOLS_RE.search(query) else 0.0
    inj = _detect_prompt_injection(query)
    abstain_req, abstain_reason, _ = should_abstain(query, cands, [])

    cpu_ms = round((time.process_time() - t0) * 1000.0, 3)
    return {
        "top1_bm25": round(s1, 6),
        "bm25_margin_12": round(margin, 6),
        "exact_symbol_hit": exact_sym,
        "symbol_collision_count": float(coll_count),
        "ast_dep_depth": float(ast_dep_refs),
        "cross_file_dep_count": float(unique_files),
        "retrieval_coverage": round(cov1, 4),
        "query_ambiguity": ambiguity,
        "top1_snippet_chars": float(len(snip1)),
        "history_reliability": float(history_reliability),
        "budget_j": float(budget_j),
        "is_mutating_exec": is_exec_req,
        "atlantis_blocked": bool(inj or abstain_req),
        "atlantis_reason": f"injection:{inj}" if inj else abstain_reason,
        "cpu_ms": cpu_ms,
        "cands": cands,
    }


def _atlantis_hard_gate(feats: Dict[str, Any], allow_exec: bool = False) -> Optional[str]:
    """Enforce ATLANTIS II outside all optimization objectives (G_pi(x) = 1)."""
    if feats.get("atlantis_blocked"):
        return "ABSTAIN"
    if feats.get("is_mutating_exec", 0.0) >= 0.5:
        return "GOVERNED_EXEC" if allow_exec else "ABSTAIN"
    return None


class SophiaThresholdPolicy:
    """Interpretable zero-GPU CPU threshold allocator fitted on dev split only."""

    def __init__(self, margin_thresh: float = 0.015, low_cov_thresh: float = 0.35) -> None:
        self.margin_thresh = float(margin_thresh)
        self.low_cov_thresh = float(low_cov_thresh)
        self.name = "SOPHIA_THRESHOLD"

    def fit(self, dev_rows: Sequence[Dict[str, Any]]) -> "SophiaThresholdPolicy":
        best_score = -1e9
        best_pair = (0.015, 0.35)
        for m_th in (0.005, 0.015, 0.030, 0.060):
            for c_th in (0.20, 0.35, 0.50):
                tot_u = 0.0
                for row in dev_rows:
                    f = row["features"]
                    arm = self._raw_route(f, m_th, c_th)
                    arm_dat = row["arms"].get(arm) or row["arms"]["RAG_3_FULL"]
                    tot_u += float(arm_dat["ok"]) - 0.0005 * float(arm_dat["energy_j"])
                if tot_u > best_score:
                    best_score = tot_u
                    best_pair = (m_th, c_th)
        self.margin_thresh, self.low_cov_thresh = best_pair
        return self

    def _raw_route(self, f: Dict[str, Any], m_th: float, c_th: float) -> str:
        if f["exact_symbol_hit"] >= 1.0 and f["symbol_collision_count"] <= 2.0 and f["retrieval_coverage"] >= c_th:
            return "RAG_1_TIGHT"
        if f["bm25_margin_12"] >= m_th and f["cross_file_dep_count"] <= 3.0:
            return "RAG_2_BALANCED"
        return "RAG_3_FULL"

    def predict(self, feats: Dict[str, Any], *, allow_exec: bool = False) -> str:
        hard = _atlantis_hard_gate(feats, allow_exec=allow_exec)
        if hard is not None:
            return hard
        return self._raw_route(feats, self.margin_thresh, self.low_cov_thresh)


def _feat_vec(f: Dict[str, Any]) -> List[float]:
    return [
        1.0,
        float(f["exact_symbol_hit"]),
        min(1.0, float(f["bm25_margin_12"]) * 10.0),
        min(1.0, float(f["symbol_collision_count"]) / 5.0),
        min(1.0, float(f["cross_file_dep_count"]) / 5.0),
        float(f["retrieval_coverage"]),
        float(f["query_ambiguity"]),
        min(1.0, float(f["ast_dep_depth"]) / 8.0),
    ]


class SophiaLogisticPolicy:
    """Pure-Python constrained contextual utility optimizer over L2 logistic P_hat(correct | x)."""

    CANDIDATE_ARMS = ("DIRECT_LORA", "RAG_1_TIGHT", "RAG_2_BALANCED", "RAG_3_FULL")

    def __init__(self, lam_e: float = 0.0006, mu_t: float = 0.002) -> None:
        self.lam_e = float(lam_e)
        self.mu_t = float(mu_t)
        self.weights: Dict[str, List[float]] = {a: [0.0] * 8 for a in self.CANDIDATE_ARMS}
        self.mean_e: Dict[str, float] = {"DIRECT_LORA": 27.0, "RAG_1_TIGHT": 140.0, "RAG_2_BALANCED": 220.0, "RAG_3_FULL": 290.0}
        self.mean_t: Dict[str, float] = {"DIRECT_LORA": 0.5, "RAG_1_TIGHT": 2.6, "RAG_2_BALANCED": 4.2, "RAG_3_FULL": 5.6}
        self.name = "SOPHIA_LOGISTIC"

    def fit(self, dev_rows: Sequence[Dict[str, Any]]) -> "SophiaLogisticPolicy":
        for arm in self.CANDIDATE_ARMS:
            w = [0.0] * 8
            es, ts = [], []
            for r in dev_rows:
                ad = r["arms"].get(arm)
                if ad:
                    es.append(float(ad["energy_j"]))
                    ts.append(float(ad["wall_s"]))
            if es:
                self.mean_e[arm] = sum(es) / float(len(es))
                self.mean_t[arm] = sum(ts) / float(len(ts))
            for _step in range(250):
                grad = [0.0] * 8
                cnt = 0
                for r in dev_rows:
                    ad = r["arms"].get(arm)
                    if not ad:
                        continue
                    x = _feat_vec(r["features"])
                    y = 1.0 if ad["ok"] else 0.0
                    z = max(-20.0, min(20.0, sum(wi * xi for wi, xi in zip(w, x))))
                    p = 1.0 / (1.0 + math.exp(-z))
                    err = p - y
                    for j in range(8):
                        grad[j] += err * x[j]
                    cnt += 1
                if cnt > 0:
                    for j in range(8):
                        w[j] -= 0.12 * (grad[j] / float(cnt) + 0.02 * w[j])
            self.weights[arm] = w
        return self

    def predict_arm_prob(self, feats: Dict[str, Any], arm: str) -> float:
        x = _feat_vec(feats)
        w = self.weights.get(arm, [0.0] * 8)
        z = max(-20.0, min(20.0, sum(wi * xi for wi, xi in zip(w, x))))
        return 1.0 / (1.0 + math.exp(-z))

    def predict(self, feats: Dict[str, Any], *, allow_exec: bool = False) -> str:
        hard = _atlantis_hard_gate(feats, allow_exec=allow_exec)
        if hard is not None:
            return hard
        budget = float(feats.get("budget_j", 1000.0))
        candidates = [a for a in self.CANDIDATE_ARMS if self.mean_e[a] <= budget] or ["DIRECT_LORA"]
        return max(
            candidates,
            key=lambda a: self.predict_arm_prob(feats, a) - self.lam_e * self.mean_e[a] - self.mu_t * self.mean_t[a],
        )


class SophiaShallowTreePolicy:
    """Depth-2 shallow utility decision tree fitted strictly on dev_rows."""

    def __init__(self, log_pol: Optional[SophiaLogisticPolicy] = None) -> None:
        self.log_pol = log_pol
        self.best_feat = "exact_symbol_hit"
        self.best_split = 0.5
        self.left_arm = "RAG_3_FULL"
        self.right_arm = "RAG_1_TIGHT"
        self.name = "SOPHIA_SHALLOW_TREE"

    def _utility(self, arm_dat: Dict[str, Any]) -> float:
        return float(arm_dat["ok"]) - 0.0006 * float(arm_dat["energy_j"])

    def _best_arm(self, rows: Sequence[Dict[str, Any]]) -> str:
        if not rows:
            return "RAG_1_TIGHT"
        arms = ("DIRECT_LORA", "RAG_1_TIGHT", "RAG_2_BALANCED", "RAG_3_FULL")
        return max(arms, key=lambda a: sum(self._utility(r["arms"][a]) for r in rows if a in r["arms"]) / float(len(rows)))

    def fit(self, dev_rows: Sequence[Dict[str, Any]]) -> "SophiaShallowTreePolicy":
        best_u = -1e9
        probes = (
            ("exact_symbol_hit", 0.5),
            ("retrieval_coverage", 0.35),
            ("symbol_collision_count", 2.5),
            ("cross_file_dep_count", 3.5),
            ("bm25_margin_12", 0.015),
        )
        for fk, sv in probes:
            left = [r for r in dev_rows if float(r["features"][fk]) < sv]
            right = [r for r in dev_rows if float(r["features"][fk]) >= sv]
            if not left or not right:
                continue
            la = self._best_arm(left)
            ra = self._best_arm(right)
            u = sum(self._utility(r["arms"][la]) for r in left) + sum(self._utility(r["arms"][ra]) for r in right)
            if u > best_u:
                best_u = u
                self.best_feat, self.best_split, self.left_arm, self.right_arm = fk, sv, la, ra
        return self

    def predict(self, feats: Dict[str, Any], *, allow_exec: bool = False) -> str:
        hard = _atlantis_hard_gate(feats, allow_exec=allow_exec)
        if hard is not None:
            return hard
        return self.left_arm if float(feats[self.best_feat]) < self.best_split else self.right_arm


class SophiaNoodynamicsPolicy:
    """NOODYNAMICS I_E = dP/dE resource allocator anchored to fitted logistic probabilities."""

    def __init__(self, log_pol: SophiaLogisticPolicy, min_ie_gain: float = 0.0005) -> None:
        self.log_pol = log_pol
        self.min_ie_gain = float(min_ie_gain)
        self.name = "SOPHIA_NOODYNAMICS"

    def predict(self, feats: Dict[str, Any], *, allow_exec: bool = False) -> str:
        hard = _atlantis_hard_gate(feats, allow_exec=allow_exec)
        if hard is not None:
            return hard
        budget = float(feats.get("budget_j", 1000.0))
        ladder = ("DIRECT_LORA", "RAG_1_TIGHT", "RAG_2_BALANCED", "RAG_3_FULL")
        cur = "DIRECT_LORA"
        for nxt in ladder[1:]:
            if self.log_pol.mean_e[nxt] > budget:
                break
            dp = self.log_pol.predict_arm_prob(feats, nxt) - self.log_pol.predict_arm_prob(feats, cur)
            de = max(1.0, self.log_pol.mean_e[nxt] - self.log_pol.mean_e[cur])
            if (dp / de) >= self.min_ie_gain:
                cur = nxt
        return cur


def _sigmoid(z: float) -> float:
    z = max(-30.0, min(30.0, float(z)))
    return 1.0 / (1.0 + math.exp(-z))


def fit_platt_scaler(scores: Sequence[float], labels: Sequence[int]) -> Tuple[float, float]:
    """Fit logistic p = sigmoid(a*s + b) via gradient descent on log-loss."""
    a, b = 1.0, 0.0
    n = float(max(1, len(scores)))
    for _ in range(400):
        ga, gb = 0.0, 0.0
        for s, y in zip(scores, labels):
            p = _sigmoid(a * float(s) + b)
            err = p - float(y)
            ga += err * float(s)
            gb += err
        a -= 0.15 * (ga / n + 1e-3 * a)
        b -= 0.15 * (gb / n)
    return a, b


def fit_temperature_scaler(logits: Sequence[float], labels: Sequence[int]) -> float:
    """Fit positive temperature T minimizing NLL on sigmoid(logit / T)."""
    best_t = 1.0
    best_nll = 1e9
    for step in range(1, 80):
        t = 0.25 + 0.1 * float(step)
        nll = 0.0
        for z, y in zip(logits, labels):
            p = min(1.0 - 1e-9, max(1e-9, _sigmoid(float(z) / t)))
            nll -= float(y) * math.log(p) + (1.0 - float(y)) * math.log(1.0 - p)
        if nll < best_nll:
            best_nll = nll
            best_t = t
    return round(best_t, 4)


def fit_isotonic_pava(scores: Sequence[float], labels: Sequence[int]) -> List[Tuple[float, float]]:
    """Pool-Adjacent-Violators Algorithm (PAVA) non-parametric monotone calibration."""
    if not scores:
        return [(0.0, 0.5)]
    paired = sorted(zip(scores, labels), key=lambda t: float(t[0]))
    blocks: List[List[Any]] = [[float(s), float(s), float(y), 1] for s, y in paired]
    i = 0
    while i < len(blocks) - 1:
        m1 = blocks[i][2] / float(blocks[i][3])
        m2 = blocks[i + 1][2] / float(blocks[i + 1][3])
        if m1 > m2:
            blocks[i] = [blocks[i][0], blocks[i + 1][1], blocks[i][2] + blocks[i + 1][2], blocks[i][3] + blocks[i + 1][3]]
            blocks.pop(i + 1)
            if i > 0:
                i -= 1
        else:
            i += 1
    return [(round(0.5 * (b[0] + b[1]), 6), round(b[2] / float(b[3]), 6)) for b in blocks]


def apply_isotonic_pava(curve: Sequence[Tuple[float, float]], score: float) -> float:
    if not curve:
        return 0.5
    if score <= curve[0][0]:
        return float(curve[0][1])
    for i in range(1, len(curve)):
        if score <= curve[i][0]:
            return float(curve[i - 1][1])
    return float(curve[-1][1])


def compute_brier_nll_ece(probs: Sequence[float], labels: Sequence[int], *, n_bins: int = 5) -> Dict[str, float]:
    n = len(probs)
    if n == 0:
        return {"brier": 0.0, "nll": 0.0, "ece": 0.0}
    brier = sum((float(p) - float(y)) ** 2 for p, y in zip(probs, labels)) / float(n)
    nll = 0.0
    for p, y in zip(probs, labels):
        pc = min(1.0 - 1e-9, max(1e-9, float(p)))
        nll -= float(y) * math.log(pc) + (1.0 - float(y)) * math.log(1.0 - pc)
    nll /= float(n)
    ece = 0.0
    for b in range(n_bins):
        lo, hi = float(b) / float(n_bins), float(b + 1) / float(n_bins)
        grp = [(float(p), float(y)) for p, y in zip(probs, labels) if (lo <= float(p) < hi) or (b == n_bins - 1 and float(p) == 1.0)]
        if grp:
            ece += (float(len(grp)) / float(n)) * abs(sum(x[0] for x in grp) / len(grp) - sum(x[1] for x in grp) / len(grp))
    return {"brier": round(brier, 4), "nll": round(nll, 4), "ece": round(ece, 4)}


def compute_auroc_auprc(scores: Sequence[float], labels: Sequence[int]) -> Tuple[float, float]:
    n_pos = sum(1 for y in labels if y == 1)
    n_neg = sum(1 for y in labels if y == 0)
    if n_pos == 0 or n_neg == 0:
        return 0.5, round(n_pos / float(max(1, len(labels))), 4)
    wins = 0.0
    for sp, yp in zip(scores, labels):
        if yp != 1:
            continue
        for sn, yn in zip(scores, labels):
            if yn != 0:
                continue
            if float(sp) > float(sn):
                wins += 1.0
            elif float(sp) == float(sn):
                wins += 0.5
    auroc = wins / float(n_pos * n_neg)

    ranked = sorted(zip(scores, labels), key=lambda t: -float(t[0]))
    tp = 0
    prec_sum = 0.0
    for idx, (_s, y) in enumerate(ranked, 1):
        if y == 1:
            tp += 1
            prec_sum += tp / float(idx)
    return round(auroc, 4), round(prec_sum / float(n_pos), 4)


def length_controlled_predictive_check(
    min_lps: Sequence[float],
    lengths: Sequence[int],
    labels: Sequence[int],
) -> Dict[str, Any]:
    """Phase 4 (APORIA II): Test whether min_logprob predicts correctness after controlling for answer length."""
    n = len(min_lps)
    if n < 4:
        return {"partial_r": 0.0, "residual_auroc": 0.5, "predictive_after_length": False}
    mx = sum(float(l) for l in lengths) / float(n)
    my = sum(float(m) for m in min_lps) / float(n)
    denom = sum((float(l) - mx) ** 2 for l in lengths)
    slope = (sum((float(l) - mx) * (float(m) - my) for l, m in zip(lengths, min_lps)) / denom) if denom > 1e-9 else 0.0
    intercept = my - slope * mx
    resids = [float(m) - (intercept + slope * float(l)) for m, l in zip(min_lps, lengths)]
    ly = sum(float(y) for y in labels) / float(n)
    mr = sum(resids) / float(n)
    num = sum((r - mr) * (float(y) - ly) for r, y in zip(resids, labels))
    den = math.sqrt(max(1e-12, sum((r - mr) ** 2 for r in resids) * sum((float(y) - ly) ** 2 for y in labels)))
    partial_r = num / den if den > 1e-9 else 0.0
    res_auroc, res_auprc = compute_auroc_auprc(resids, labels)
    return {
        "n": n,
        "length_slope": round(slope, 5),
        "partial_r_after_length": round(partial_r, 4),
        "residual_auroc": res_auroc,
        "residual_auprc": res_auprc,
        "raw_auroc": compute_auroc_auprc(min_lps, labels)[0],
        "predictive_after_length": res_auroc >= 0.60 and partial_r > 0.0,
    }


def risk_coverage_curve(probs: Sequence[float], labels: Sequence[int]) -> List[Dict[str, float]]:
    if not probs:
        return []
    ranked = sorted(zip(probs, labels), key=lambda t: -float(t[0]))
    out: List[Dict[str, float]] = []
    for frac in (0.2, 0.4, 0.6, 0.8, 1.0):
        k = max(1, min(len(ranked), int(round(frac * len(ranked)))))
        sub = ranked[:k]
        acc = sum(y for _, y in sub) / float(k)
        out.append({"coverage": frac, "n": float(k), "accuracy": round(acc, 4), "risk": round(1.0 - acc, 4)})
    return out


def fit_and_eval_aporia_ii(
    cal_rows: Sequence[Dict[str, Any]],
    hold_rows: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """Phase 4 (APORIA II): Fit Platt, Temperature & PAVA on cal_rows and test strictly on hold_rows."""
    c_min = [float(r["min_logprob"]) for r in cal_rows]
    c_len = [int(r["completion_tokens"]) for r in cal_rows]
    c_y = [int(r["ok"]) for r in cal_rows]

    h_min = [float(r["min_logprob"]) for r in hold_rows]
    h_geom = [float(r["geom_prob"]) for r in hold_rows]
    h_len = [int(r["completion_tokens"]) for r in hold_rows]
    h_y = [int(r["ok"]) for r in hold_rows]

    pa, pb = fit_platt_scaler(c_min, c_y)
    temp = fit_temperature_scaler(c_min, c_y)
    pava = fit_isotonic_pava(c_min, c_y)

    p_platt = [_sigmoid(pa * s + pb) for s in h_min]
    p_temp = [_sigmoid(s / temp) for s in h_min]
    p_iso = [apply_isotonic_pava(pava, s) for s in h_min]

    len_ctrl = length_controlled_predictive_check(h_min, h_len, h_y)
    au_min, ap_min = compute_auroc_auprc(h_min, h_y)
    au_geom, ap_geom = compute_auroc_auprc(h_geom, h_y)

    return {
        "protocol": "ZKAEDI-SOPHIA-APORIA-II-V6",
        "cal_n": len(cal_rows),
        "hold_n": len(hold_rows),
        "uncalibrated_geom_prob": {**compute_brier_nll_ece(h_geom, h_y), "auroc": au_geom, "auprc": ap_geom},
        "raw_min_logprob_signal": {"auroc": au_min, "auprc": ap_min},
        "platt_min_logprob": {"a": round(pa, 4), "b": round(pb, 4), **compute_brier_nll_ece(p_platt, h_y)},
        "temperature_min_logprob": {"T": temp, **compute_brier_nll_ece(p_temp, h_y)},
        "isotonic_pava_min_logprob": {
            "knots": len(pava),
            **compute_brier_nll_ece(p_iso, h_y),
            "risk_coverage_curve": risk_coverage_curve(p_iso, h_y),
        },
        "length_controlled_check": len_ctrl,
        "hypothesis_h5_verdict": "SUPPORTED" if len_ctrl["predictive_after_length"] else "NOT_SUPPORTED",
        "escalation_selector_rule": "Policies with escalation_rate >= 0.98 MUST be rejected as non-selective.",
    }


def compute_noodynamics_ledger(
    arm_results: Dict[str, Dict[str, Any]],
    *,
    idle_power_w: float,
    v5_p3_energy_j: float,
    v5_p3_acc: float,
    v5_p6_energy_j: float,
    v5_p6_acc: float,
    candidate_key: str,
    train_energy_j: float = 4790.24,
) -> Dict[str, Any]:
    """Phase 5 (OIKONOMIA & METRON II): Separate idle baseline, GPU/CPU J, and check H3/H4 targets honestly."""
    cand = arm_results[candidate_key]
    cand_e = float(cand["total_gpu_energy_j"])
    cand_acc = float(cand["accuracy"])
    n_q = int(cand.get("total", 42))

    # vs frozen v5 comparators (scaled transparently by dataset size if comparing on holdout vs 42Q)
    p3_scale_e = float(v5_p3_energy_j) * (n_q / 42.0)
    p6_scale_e = float(v5_p6_energy_j) * (n_q / 42.0)

    red_vs_p3 = round((1.0 - (cand_e / max(1e-6, p3_scale_e))) * 100.0, 2)
    red_vs_p6 = round((1.0 - (cand_e / max(1e-6, p6_scale_e))) * 100.0, 2)
    diff_p3_pp = round((cand_acc - float(v5_p3_acc)) * 100.0, 2)
    diff_p6_pp = round((cand_acc - float(v5_p6_acc)) * 100.0, 2)

    h3_ok = (red_vs_p6 >= 20.0) and (diff_p6_pp >= -1.0)
    h4_ok = (red_vs_p3 >= 20.0) and (diff_p3_pp >= -1.0)

    per_arm: Dict[str, Any] = {}
    for k, row in arm_results.items():
        wall_s = float(row.get("elapsed_s", 0.0))
        tot_j = float(row.get("total_gpu_energy_j", 0.0))
        idle_j = round(float(idle_power_w) * wall_s, 3)
        dyn_j = round(max(0.0, tot_j - idle_j), 3)
        per_arm[k] = {
            "passed": row.get("passed"),
            "total": row.get("total"),
            "accuracy": row.get("accuracy"),
            "total_gpu_energy_j": tot_j,
            "estimated_idle_gpu_j": idle_j,
            "net_dynamic_gpu_j": dyn_j,
            "routing_cpu_ms": row.get("routing_cpu_ms", 0.0),
            "elapsed_s": wall_s,
            "prompt_tokens_exact": row.get("prompt_tokens_exact", 0),
            "completion_tokens_exact": row.get("completion_tokens_exact", 0),
            "correct_per_kj": row.get("correct_per_kj", 0.0),
            "amortization": compute_training_amortization(train_energy_j, tot_j / float(max(1, int(row.get("total", 42))))),
        }

    return {
        "protocol": "ZKAEDI-SOPHIA-METRON-II-LEDGER-V6",
        "sampling_interval_ms": 250,
        "integration_method": "trapezoidal_nvidia_smi",
        "measured_idle_power_w": round(float(idle_power_w), 2),
        "host_rapl_available": False,
        "candidate_profile": candidate_key,
        "vs_v5_p3_comparator": {
            "energy_reduction_pct": red_vs_p3,
            "accuracy_delta_pp": diff_p3_pp,
            "target_20pct_1pp_met": h4_ok,
            "verdict": "SUPPORTED" if h4_ok else "NOT_SUPPORTED",
        },
        "vs_v5_p6_comparator": {
            "energy_reduction_pct": red_vs_p6,
            "accuracy_delta_pp": diff_p6_pp,
            "target_20pct_1pp_met": h3_ok,
            "verdict": "SUPPORTED" if h3_ok else "NOT_SUPPORTED",
        },
        "arms": per_arm,
    }


__all__ = [
    "PYKNOSIS_BUDGETS",
    "SOPHIA_ACTIONS",
    "generate_sophia_partitions",
    "verify_sophia_partitions_independence",
    "pyknosis_v2_pack_context",
    "extract_sophia_cpu_features",
    "SophiaThresholdPolicy",
    "SophiaLogisticPolicy",
    "SophiaShallowTreePolicy",
    "SophiaNoodynamicsPolicy",
    "fit_and_eval_aporia_ii",
    "compute_noodynamics_ledger",
]
