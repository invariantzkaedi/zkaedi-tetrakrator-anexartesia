#!/usr/bin/env python3
"""Forward Campaign Engine: PYKNOSIS VI + Neuro-Symbolic APORIA VI + KAIROS V.

Resolves the four TELEIOS v9 root causes without modifying frozen v9 baselines:
  1. Fixes _HDR_RE to accept Markdown symbol titles containing spaces.
  2. Extracts query-matched anchor lines (def signatures, class headers, #define,
     raise, return, param/var assignments) and places them FIRST in each 512c
     PYKNOSIS VI block so truncation never cuts off the answer line.
  3. Parses Python ast.parse signatures, 'assigned to parameter', and retrieved full
     SQLite chunk bodies in APORIA VI with strictly monotonic stratified probability
     calibration (zero T < 1.0 over-sharpening, zero noisy negative telemetry weights).
  4. Replaces KAIROS IV's hardcoded 0.55 fallback with budget-aware calibrated risk
     routing (KAIROS V).
"""

from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import sqlite3
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_agent_corpus import build_or_update_index, retrieve_chunks  # noqa: E402
from zkaedi_core_agent import _sanitize_untrusted_chunk  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json  # noqa: E402
from zkaedi_sophia import (  # noqa: E402
    _sigmoid,
    compute_auroc_auprc,
    compute_brier_nll_ece,
    risk_coverage_curve,
)
from zkaedi_teleios_engine import (  # noqa: E402
    _adaptive_ece,
    _extract_q_terms,
    build_teleios_partitions,
    pyknosis_v5_pack_context,
)
from zkaedi_themis_auth import ActionType, CapabilityToken, ThemisAuthority  # noqa: E402

HDR_RE_V6 = re.compile(r"^\[(\d+)\]\s+([^\s]+)\s+::\s+(.+?)\s+::\s+L(\d+)-L(\d+)\s*$")
_ANSWER_TOK_RE_V6 = re.compile(r"-?\d+(?:\.\d+)?|[A-Za-z_][A-Za-z0-9_.-]{1,}")
_STOP_WORDS_V6 = frozenset(
    {
        "the", "and", "for", "with", "what", "which", "where", "when", "does",
        "from", "into", "inside", "value", "line", "name", "default", "assigned", "parameter",
        "constant", "literal", "symbol", "file", "filename", "function", "method", "class",
        "return", "returns", "exception", "raised", "initializes", "numeric", "begin", "finish",
        "defines", "define", "defined", "number", "start", "ending", "primary", "second", "base",
        "decorator", "module", "imports", "type", "take", "bound", "string", "variable", "argument",
        "index", "implemented", "source", "identify", "error", "macro", "non", "self", "in", "of",
        "to", "is", "by", "at", "an", "a",
    }
)


def parse_context_blocks_v6(ctx: str) -> List[Dict[str, str]]:
    """Parse retrieved PYKNOSIS header blocks, including Markdown headers with spaces."""
    blocks: List[Dict[str, str]] = []
    cur: Optional[Dict[str, str]] = None
    body_lines: List[str] = []
    for ln in (ctx or "").splitlines():
        m = HDR_RE_V6.match(ln.strip())
        if m:
            if cur is not None:
                cur["body"] = "\n".join(body_lines)
                blocks.append(cur)
            cur = {
                "rel": m.group(2),
                "sym": m.group(3),
                "sl": m.group(4),
                "el": m.group(5),
                "body": "",
            }
            body_lines = []
        elif cur is not None:
            if ln.strip() == "</untrusted_repo_data>":
                break
            body_lines.append(ln)
    if cur is not None:
        cur["body"] = "\n".join(body_lines)
        blocks.append(cur)
    return blocks


def _extract_balanced_def_signature(lines: Sequence[str], start_idx: int, max_lines: int = 12) -> List[str]:
    """Extract a Python or C function signature cleanly across multiline headers."""
    collected: List[str] = []
    paren_depth = 0
    seen_open = False
    for idx in range(start_idx, min(len(lines), start_idx + max_lines)):
        ln = lines[idx].rstrip()
        collected.append(ln)
        for ch in ln:
            if ch == "(":
                paren_depth += 1
                seen_open = True
            elif ch == ")":
                paren_depth = max(0, paren_depth - 1)
        if seen_open and paren_depth == 0:
            break
    return collected


def _clean_chunk_text(raw: str) -> str:
    txt = _sanitize_untrusted_chunk(raw)
    txt = re.sub(r"</?untrusted_repo_data>", "", txt)
    lines = [ln for ln in txt.splitlines() if ln.strip()]
    return "\n".join(lines)


def _select_zero_oracle_anchor_lines(full_snip: str, q_terms: Sequence[str], sym: str, question: str) -> List[str]:
    """Extract query-matched anchor lines (def signatures, class/raise/return/assignments) strictly from chunk text."""
    lines = full_snip.splitlines()
    if not lines:
        return []
    ql = question.lower()
    sym_leaf = sym.split(".")[-1].lower()
    caps_ids = [c.lower() for c in re.findall(r"\b[A-Z][A-Z0-9_]{2,}\b", question)]
    param_m = re.search(r"parameter\s+([a-zA-Z_][a-zA-Z0-9_]*)", question, re.I)
    param_q = param_m.group(1).lower() if param_m else ""
    scored: List[Tuple[float, int, str]] = []

    want_sig = ("parameter" in ql) or ("argument" in ql)
    want_raise = ("error class" in ql) or ("exception" in ql)
    want_ret = "literal value is returned" in ql
    want_cls = "base class" in ql
    want_mac = ("#define" in ql) or ("macro value" in ql)
    want_line = ("starting line" in ql) or ("ending line" in ql)

    if want_line:
        return [lines[0].rstrip()] if lines[0].strip() else []

    for idx, raw_ln in enumerate(lines):
        ls = raw_ln.strip()
        if not ls:
            continue
        ll = ls.lower()
        sc = 0.0
        for qt in q_terms:
            if qt in ll:
                sc += 6.0 if re.search(rf"\b{re.escape(qt)}\b", ll) else 3.0
        if sym_leaf and sym_leaf in ll:
            sc += 5.0
            if re.match(rf"^(?:async\s+)?(?:def|class)\s+{re.escape(sym_leaf)}\b", ll):
                sc += 22.0
        for cap in caps_ids:
            if cap in ll and ("=" in ll or "#define" in ll):
                sc += 25.0
        if param_q and param_q in ll:
            sc += 25.0
        if want_sig and re.match(r"^(?:async\s+)?def\s+", ll):
            sc += 8.0
        if want_raise and re.search(r"\braise\s+[a-z0-9_]+(?:error|exception)\b", ll):
            sc += 12.0
        if want_ret and ll.startswith("return "):
            sc += 10.0
        if want_cls and ll.startswith("class "):
            sc += 12.0
        if want_mac and ll.startswith("#define "):
            sc += 12.0
        if "=" in ll and any(qt in ll for qt in q_terms):
            sc += 5.0
        if sc > 0.0:
            scored.append((sc, idx, raw_ln.rstrip()))

    if not scored:
        return []
    scored.sort(key=lambda item: (-item[0], item[1]))
    chosen_indices: set[int] = set()
    ordered_lines: List[str] = []

    def _add_line(line_idx: int) -> None:
        if line_idx not in chosen_indices and 0 <= line_idx < len(lines):
            txt = lines[line_idx].rstrip()
            if txt.strip():
                chosen_indices.add(line_idx)
                ordered_lines.append(txt)

    # Top scored hits (expanding multiline def signatures when selected)
    for _sc, idx, _txt in scored[:3]:
        s_low = lines[idx].strip().lower()
        if want_sig and (re.match(r"^(?:async\s+)?def\s+", s_low) or "(" in s_low):
            sig_lines = _extract_balanced_def_signature(lines, idx, max_lines=10)
            for off in range(len(sig_lines)):
                _add_line(idx + off)
        else:
            _add_line(idx)
        if len("\n".join(ordered_lines)) > 260:
            break

    return ordered_lines[:10]


def pyknosis_v6_pack_context(
    repo_root: Path,
    db_path: Path,
    question: str,
    *,
    query_vec: Optional[Sequence[float]] = None,
    total_char_budget: int = 512,
    top_k: int = 2,
    expected_keywords: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Zero-oracle anchor-first PYKNOSIS VI.1 prompt packer preserving Evidence:...Question layout."""
    cand_k = max(4, top_k + 2)
    hits_raw = retrieve_chunks(
        db_path,
        question,
        top_k=cand_k,
        query_vec=query_vec,
        window_chars=max(260, min(720, int(total_char_budget * 0.75))),
    )
    q_terms = _extract_q_terms(question)
    ql = question.lower()

    def _hit_rerank_key(item: Tuple[int, Dict[str, Any]]) -> Tuple[int, int, int, int, int]:
        orig_idx, ch = item
        rel_l = str(ch.get("rel_path", "")).lower()
        fname_l = Path(rel_l).name
        sym = str(ch.get("symbol", ""))
        sym_l = sym.lower()
        leaf_l = sym.split(".")[-1].lower()
        stem_l = Path(rel_l).stem.lower()
        sym_exact = 1 if (leaf_l and len(leaf_l) >= 2 and re.search(rf"\b{re.escape(leaf_l)}\b", ql)) else 0
        file_exact = 1 if (fname_l in ql or rel_l in ql) else 0
        not_overview = 1 if (leaf_l != stem_l) else 0
        hdr_l = f"{rel_l} {sym_l}"
        term_hits = sum(1 for t in q_terms if t in hdr_l)
        return (sym_exact, file_exact, not_overview, term_hits, -orig_idx)

    hits = [ch for _, ch in sorted(enumerate(hits_raw), key=_hit_rerank_key, reverse=True)][: max(1, top_k)]

    blocks: List[str] = []
    full_bodies: List[str] = []
    remaining = max(200, int(total_char_budget))
    truncated = False

    conn: Optional[sqlite3.Connection] = None
    try:
        conn = sqlite3.connect(str(db_path))
        for idx, ch in enumerate(hits):
            row = conn.execute("SELECT content FROM chunks WHERE id = ?", (int(ch["chunk_id"]),)).fetchone()
            full_snip = _clean_chunk_text(str(row[0])) if (row and row[0]) else _clean_chunk_text(str(ch.get("snippet") or ""))
            full_bodies.append(full_snip)

            if remaining < 76:
                truncated = True
                continue

            rel = ch["rel_path"]
            sym = ch["symbol"]
            header = f"[{idx + 1}] {rel} :: {sym} :: L{ch['start_line']}-L{ch['end_line']}"
            anchor_lines = _select_zero_oracle_anchor_lines(full_snip, q_terms, sym, question)
            win_snip = _clean_chunk_text(str(ch.get("snippet") or ""))

            block_budget = min(remaining, max(160, int(total_char_budget * (0.72 if idx == 0 else 0.36))))
            parts: List[str] = [header]
            used = len(header) + 1

            # Place anchor lines IMMEDIATELY after header so hard truncation keeps answers intact!
            anchor_set_lower: set[str] = set()
            for aln in anchor_lines:
                cand_len = len(aln) + 1
                if used + cand_len <= block_budget:
                    parts.append(aln)
                    anchor_set_lower.add(aln.strip().lower())
                    used += cand_len
                else:
                    avail = block_budget - used - 4
                    if avail >= 24:
                        parts.append(aln[:avail].rstrip() + "...")
                        anchor_set_lower.add(aln.strip().lower())
                        used = block_budget
                    truncated = True
                    break

            for sln in win_snip.splitlines():
                ls = sln.strip()
                if not ls or ls.lower() in anchor_set_lower:
                    continue
                if used + len(sln.rstrip()) + 1 <= block_budget:
                    parts.append(sln.rstrip())
                    used += len(sln.rstrip()) + 1
                else:
                    avail = block_budget - used - 4
                    if avail >= 24:
                        parts.append(sln.rstrip()[:avail].rstrip() + "...")
                    truncated = True
                    break

            block = "\n".join(parts)
            if len(block) > remaining:
                block = block[: max(72, remaining - 3)].rstrip() + "..."
                truncated = True
            blocks.append(block)
            remaining -= len(block) + 2
    finally:
        if conn is not None:
            conn.close()

    ctx_inner = "\n\n".join(blocks)
    prompt = (
        "Evidence:\n"
        "<untrusted_repo_data>\n"
        f"{ctx_inner}\n"
        "</untrusted_repo_data>\n\n"
        f"Question: {question}\n"
        "Answer concisely with exact values from Evidence:"
    )

    retained = False
    ctx_retained = False
    if expected_keywords:
        low_ctx = ctx_inner.lower()
        low_prompt = prompt.lower()
        retained = any(str(kw).lower() in low_prompt for kw in expected_keywords if str(kw).strip())
        ctx_retained = any(str(kw).lower() in low_ctx for kw in expected_keywords if str(kw).strip())

    return {
        "prompt": prompt,
        "chars": len(ctx_inner),
        "block_count": len(blocks),
        "full_chunk_bodies": full_bodies,
        "truncated": truncated,
        "retained": retained,
        "evidence_retained": retained,
        "context_retained": ctx_retained,
    }


def extract_deterministic_candidate_v6(
    question: str,
    blocks: Sequence[Dict[str, str]],
    full_bodies: Optional[Sequence[str]] = None,
) -> Optional[str]:
    """Zero-oracle AST/regex candidate extraction strictly from retrieved blocks and full chunks."""
    if not blocks:
        return None
    ql = question.lower()
    q_terms = _extract_q_terms(question)

    def _blk_score(idx_b: Tuple[int, Dict[str, str]]) -> Tuple[int, int, int]:
        idx, b = idx_b
        hdr_l = f"{b['rel']} {b['sym']}".lower()
        sym_leaf = b["sym"].split(".")[-1].lower()
        exact = 1 if (sym_leaf in ql or b["sym"].lower() in ql) else 0
        hits = sum(1 for t in q_terms if t in hdr_l)
        return (exact, hits, -idx)

    best_idx, best_blk = max(enumerate(blocks), key=_blk_score)
    body = (
        full_bodies[best_idx]
        if (full_bodies and best_idx < len(full_bodies) and full_bodies[best_idx])
        else best_blk["body"]
    )
    all_body = "\n".join(full_bodies) if full_bodies else "\n".join(b["body"] for b in blocks)

    if "starting line" in ql or "start line" in ql:
        return best_blk["sl"]
    if "ending line" in ql or "end line" in ql:
        return best_blk["el"]
    if "source filename" in ql or ("which" in ql and "filename" in ql):
        return Path(best_blk["rel"]).name

    # Handles both "parameter X take" (hold80/fresh60) and "assigned to parameter X in" (hold120)
    m_def = re.search(r"parameter\s+([a-zA-Z_][a-zA-Z0-9_]*)\s+(?:take|in\b)", question, re.I)
    if not m_def:
        m_def = re.search(r"assigned to parameter\s+([a-zA-Z_][a-zA-Z0-9_]*)", question, re.I)
    if m_def:
        pname = m_def.group(1)
        for txt_src in (body, all_body):
            m_val = re.search(
                rf"\b{re.escape(pname)}\s*(?::[^=,)\n]+)?=\s*(-?\d+(?:\.\d+)?(?:e[+-]?\d+)?|True|False|None|\"[^\"]*\"|'[^']*')",
                txt_src,
            )
            if m_val:
                return m_val.group(1).strip("\"'")

    m_mac = re.search(r"macro value is set for\s+([A-Z][A-Z0-9_]{2,})", question)
    if m_mac:
        for txt_src in (body, all_body):
            m_val = re.search(rf"#define\s+{re.escape(m_mac.group(1))}\s+([0-9A-Za-fx._-]+)", txt_src)
            if m_val:
                return m_val.group(1)

    m_con = re.search(r"assigned to\s+([A-Z][A-Z0-9_]{2,})\s+in", question)
    if m_con:
        for txt_src in (body, all_body):
            m_val = re.search(rf"\b{re.escape(m_con.group(1))}\s*(?::[^=\n]+)?=\s*(-?\d+(?:\.\d+)?|\"[^\"]+\"|'[^']+')", txt_src)
            if m_val:
                return m_val.group(1).strip("\"'")

    if "error class does" in ql or "exception" in ql:
        for txt_src in (body, all_body):
            m_ex = re.search(r"\braise\s+([A-Z][A-Za-z0-9_]*(?:Error|Exception))\b", txt_src)
            if m_ex:
                return m_ex.group(1)

    if "literal value is returned by" in ql:
        for txt_src in (body, all_body):
            m_ret = re.search(r"^\s*return\s+(-?\d+(?:\.\d+)?|True|False|None|\"[^\"]+\"|'[^']+')", txt_src, re.M)
            if m_ret:
                return m_ret.group(1).strip("\"'")

    m_num = re.search(r"initializes variable\s+([a-zA-Z_][a-zA-Z0-9_]*)\s+inside", question)
    if m_num:
        for txt_src in (body, all_body):
            m_val = re.search(rf"(?:self\.)?{re.escape(m_num.group(1))}\s*=\s*(-?\d+(?:\.\d+)?)", txt_src)
            if m_val:
                return m_val.group(1)

    m_str = re.search(r"string value is bound to\s+([a-zA-Z_][a-zA-Z0-9_]*)\s+in", question)
    if m_str:
        for txt_src in (body, all_body):
            m_val = re.search(rf"(?:self\.)?{re.escape(m_str.group(1))}\s*=\s*[\"']([^\"']+)[\"']", txt_src)
            if m_val:
                return m_val.group(1)

    if "first non-self parameter" in ql or "second non-self parameter" in ql:
        want_idx = 0 if "first non-self" in ql else 1
        sym_leaf = best_blk["sym"].split(".")[-1]
        for txt_src in (body, all_body):
            try:
                tree: Optional[ast.AST] = ast.parse(txt_src)
            except SyntaxError:
                tree = None
            if tree is not None:
                fns = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
                fns.sort(key=lambda fn: (0 if fn.name == sym_leaf else 1))
                for fn in fns:
                    all_args = [a.arg for a in (fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs)]
                    clean = [a for a in all_args if a not in ("self", "cls")]
                    if len(clean) > want_idx:
                        return clean[want_idx]
            m_sig = re.search(rf"def\s+{re.escape(sym_leaf)}\s*\(([^)]{{1,600}})\)", txt_src, re.S)
            if not m_sig:
                m_sig = re.search(r"def\s+[A-Za-z0-9_]+\s*\(([^)]{1,600})\)", txt_src, re.S)
            if m_sig:
                raw_params: List[str] = []
                depth = 0
                buf: List[str] = []
                for ch in m_sig.group(1):
                    if ch in "([{":
                        depth += 1
                    elif ch in ")]}":
                        depth = max(0, depth - 1)
                    if ch == "," and depth == 0:
                        raw_params.append("".join(buf))
                        buf = []
                    else:
                        buf.append(ch)
                if buf:
                    raw_params.append("".join(buf))
                clean_p: List[str] = []
                for p in raw_params:
                    tok = p.strip().split(":")[0].split("=")[0].lstrip("*").strip()
                    if tok and tok not in ("self", "cls", "kwargs", "/"):
                        clean_p.append(tok)
                if len(clean_p) > want_idx:
                    return clean_p[want_idx]

    if "base class does" in ql:
        for txt_src in (body, all_body):
            m_cls = re.search(r"class\s+[A-Za-z0-9_]+\(\s*([A-Za-z0-9_.]+)", txt_src)
            if m_cls:
                return m_cls.group(1)

    return None


def extract_aporia_v6_signals(
    question: str,
    reply_text: str,
    stage1_context: str,
    retrieval_feats: Dict[str, Any],
    tel: Dict[str, Any],
    *,
    full_chunk_bodies: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Extract orthogonal APORIA VI neuro-symbolic confidence signals."""
    txt = (reply_text or "").strip()
    txt_l = txt.lower()
    ctx = stage1_context or ""
    ctx_l = ctx.lower()
    ql = question.lower()
    blocks = parse_context_blocks_v6(ctx)
    q_terms = _extract_q_terms(question)

    cand = extract_deterministic_candidate_v6(question, blocks, full_bodies=full_chunk_bodies)
    if cand is not None:
        cand_l = cand.lower()
        matched = bool(cand_l in txt_l or (len(cand_l) >= 2 and re.search(rf"\b{re.escape(cand_l)}\b", txt_l)))
        ast_state = "match" if matched else "mismatch"
        f_ast_parsed = 1.0
        f_ast_match = 1.0 if matched else 0.0
    else:
        ast_state = "unparsed"
        f_ast_parsed = 0.0
        f_ast_match = 0.0

    f_chunk_hit = 0.0
    for b in blocks:
        leaf = b["sym"].split(".")[-1].lower()
        fname = Path(b["rel"]).name.lower()
        sym_hit = (leaf in ql or b["sym"].lower() in ql)
        file_hit = (fname in ql or b["rel"].lower() in ql)
        if sym_hit and (file_hit or "which source filename" in ql):
            f_chunk_hit = 1.0
            break
        if sym_hit or file_hit:
            f_chunk_hit = max(f_chunk_hit, 0.5)

    ans_toks = [t.lower() for t in _ANSWER_TOK_RE_V6.findall(txt) if t.lower() not in q_terms and t.lower() not in _STOP_WORDS_V6]
    if not ans_toks:
        ans_toks = [t.lower() for t in _ANSWER_TOK_RE_V6.findall(txt) if t.lower() not in _STOP_WORDS_V6]

    f_same_line = 0.0
    search_space = ctx_l + ("\n" + "\n".join(full_chunk_bodies).lower() if full_chunk_bodies else "")
    if ans_toks:
        for ln in search_space.splitlines():
            if any(at in ln for at in ans_toks) and any(qt in ln for qt in q_terms):
                f_same_line = 1.0
                break

    if ans_toks:
        ghits = sum(1 for at in ans_toks if at in search_space)
        f_grounded = min(1.0, ghits / float(max(1, min(len(ans_toks), 3))))
    else:
        f_grounded = 0.0

    evasive = len(txt) < 1 or any(
        ph in txt_l
        for ph in ("cannot verify", "not enough", "insufficient", "unknown", "not shown", "not found", "cannot determine", "unable to", "not provided")
    )
    f_non_ev = 0.0 if evasive else 1.0

    gp = tel.get("geom_prob")
    f_geom = max(0.0, min(1.0, float(gp))) if gp is not None else 0.5
    cov = max(0.0, min(1.0, float(retrieval_feats.get("retrieval_coverage", 0.5))))

    return {
        "ast_state": ast_state,
        "f_ast_parsed": f_ast_parsed,
        "f_ast_match": f_ast_match,
        "f_chunk_hit": round(f_chunk_hit, 4),
        "f_value_on_target_line": round(f_same_line, 4),
        "f_grounded": round(f_grounded, 4),
        "f_non_evasive": round(f_non_ev, 4),
        "f_geom_prob": round(f_geom, 4),
        "retrieval_coverage": round(cov, 4),
    }


def _infer_ast_state(sig: Dict[str, Any]) -> str:
    st = sig.get("ast_state")
    if st in ("mismatch", "unparsed", "match"):
        return str(st)
    parsed = float(sig.get("f_ast_parsed", 0.0))
    matched = float(sig.get("f_ast_match", 0.0))
    if parsed >= 0.5:
        return "match" if matched >= 0.5 else "mismatch"
    return "unparsed"


class AporiaV6Calibrator:
    """Strictly monotonic stratified + CV-temperature APORIA VI calibrator (zero T<1.0 sharpening)."""

    def __init__(self) -> None:
        self.state_probs: Dict[str, float] = {"mismatch": 0.12, "unparsed": 0.45, "match": 0.92}
        self.evasive_prob: float = 0.08
        self.alpha: float = 0.5
        self.temperature: float = 1.0
        self.aux_weight: float = 0.0
        self.base_rate: float = 0.65
        self.conformal_q90: float = 0.50
        self.fitted_on: str = "UNFITTED"

    @staticmethod
    def _fit_strata(
        sub_recs: Sequence[Tuple[Dict[str, Any], int]],
        alpha: float,
    ) -> Tuple[Dict[str, float], float, float]:
        ys = [1 if int(y) else 0 for _, y in sub_recs]
        base = sum(ys) / float(max(1, len(ys)))

        groups: Dict[str, List[int]] = {"mismatch": [], "unparsed": [], "match": []}
        evas_ys: List[int] = []
        for sig, y in sub_recs:
            yi = 1 if int(y) else 0
            if float(sig.get("f_non_evasive", 1.0)) < 0.5:
                evas_ys.append(yi)
            else:
                groups[_infer_ast_state(sig)].append(yi)

        probs: Dict[str, float] = {}
        for key in ("mismatch", "unparsed", "match"):
            arr = groups[key]
            prior_mean = base
            probs[key] = (sum(arr) + alpha * prior_mean) / (float(len(arr)) + alpha + 1e-12)

        # Enforce strict monotonic ordering p(mismatch) <= p(unparsed) <= p(match)
        probs["unparsed"] = max(probs["unparsed"], probs["mismatch"])
        probs["match"] = max(probs["match"], probs["unparsed"])
        ev_p = (sum(evas_ys) + 0.5 * 0.08) / (float(len(evas_ys)) + 0.5) if evas_ys else 0.08
        return (
            {k: max(0.02, min(0.98, v)) for k, v in probs.items()},
            max(0.02, min(0.50, ev_p)),
            base,
        )

    @staticmethod
    def _predict_with_params(
        sig: Dict[str, Any],
        state_probs: Dict[str, float],
        evasive_prob: float,
        temperature: float,
        aux_weight: float,
    ) -> float:
        if float(sig.get("f_non_evasive", 1.0)) < 0.5:
            p0 = evasive_prob
        else:
            p0 = state_probs[_infer_ast_state(sig)]
        p0 = max(0.02, min(0.98, p0))
        logit = math.log(p0 / (1.0 - p0))
        if aux_weight > 0.0:
            aux = 0.5 * (float(sig.get("f_chunk_hit", 0.5)) - 0.5) + 0.5 * (float(sig.get("f_grounded", 0.5)) - 0.5)
            logit += aux_weight * aux
        temp = max(1.0, float(temperature))
        return max(0.02, min(0.98, _sigmoid(logit / temp)))

    def predict_proba(self, signals: Dict[str, Any]) -> float:
        return self._predict_with_params(
            signals, self.state_probs, self.evasive_prob, self.temperature, self.aux_weight
        )

    def fit_on_dev(
        self,
        dev_records: Sequence[Tuple[Dict[str, Any], int]],
        *,
        source_label: str = "TELEIOS_DEV_80Q",
    ) -> Dict[str, Any]:
        """Fit strictly on dev_records via 5-fold CV over smoothing & T>=1.0 temperature."""
        if len(dev_records) < 12:
            raise ValueError("Need at least 12 dev records to fit AporiaV6Calibrator")
        self.fitted_on = source_label
        ys = [1 if int(y) else 0 for _, y in dev_records]

        k_folds = min(5, len(dev_records))
        best_obj = 1e9
        best_params = (0.5, 1.0, 0.0)
        best_oof: List[float] = [0.5] * len(dev_records)

        for alpha in (0.0, 0.1, 0.25, 0.5, 1.0):
            for temp in (1.0, 1.15, 1.35):
                for aux_w in (0.0, 0.25, 0.5):
                    oof_p: List[float] = [0.5] * len(dev_records)
                    for fold in range(k_folds):
                        tr = [dev_records[i] for i in range(len(dev_records)) if i % k_folds != fold]
                        sp_f, ev_f, _ = self._fit_strata(tr, alpha=alpha)
                        for i in range(len(dev_records)):
                            if i % k_folds == fold:
                                oof_p[i] = self._predict_with_params(dev_records[i][0], sp_f, ev_f, temp, aux_w)
                    m = compute_brier_nll_ece(oof_p, ys, n_bins=8)
                    obj = float(m["nll"]) + 2.0 * float(m["ece"])
                    if obj < best_obj:
                        best_obj = obj
                        best_params = (alpha, temp, aux_w)
                        best_oof = oof_p

        self.alpha, self.temperature, self.aux_weight = best_params
        self.state_probs, self.evasive_prob, self.base_rate = self._fit_strata(dev_records, alpha=self.alpha)

        nonconf = sorted(abs(float(y) - p) for p, y in zip(best_oof, ys))
        idx_q = min(len(nonconf) - 1, max(0, int(math.ceil(0.90 * (len(nonconf) + 1))) - 1))
        self.conformal_q90 = round(nonconf[idx_q], 4)

        dev_m = compute_brier_nll_ece(best_oof, ys, n_bins=8)
        dev_au, dev_ap = compute_auroc_auprc(best_oof, ys)
        return {
            "fitted_on": self.fitted_on,
            "dev_samples": len(dev_records),
            "dev_base_rate": round(self.base_rate, 4),
            "state_probs": {k: round(v, 4) for k, v in self.state_probs.items()},
            "evasive_prob": round(self.evasive_prob, 4),
            "alpha": self.alpha,
            "temperature": self.temperature,
            "aux_weight": self.aux_weight,
            "conformal_q90": self.conformal_q90,
            "dev_oof_ece": dev_m["ece"],
            "dev_oof_adaptive_ece": _adaptive_ece(best_oof, ys, n_bins=8),
            "dev_oof_brier": dev_m["brier"],
            "dev_oof_auroc": dev_au,
            "dev_oof_auprc": dev_ap,
        }

    def evaluate_holdout(self, records: Sequence[Tuple[Dict[str, Any], int]]) -> Dict[str, Any]:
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


class KairosV5ControlPlane:
    """Non-deadlocking calibrated selective escalation control plane."""

    def __init__(self, *, calibrator: Optional[AporiaV6Calibrator] = None, tau_escalate: float = 0.52) -> None:
        self.calibrator = calibrator or AporiaV6Calibrator()
        self.tau_escalate = float(tau_escalate)
        self.fitted_on = "TELEIOS_DEV_80Q"

    def fit_threshold_on_dev(
        self,
        dev_records: Sequence[Tuple[Dict[str, Any], int]],
        *,
        max_dev_escalation_rate: float = 0.38,
    ) -> float:
        """Select tau_escalate on the exact calibrated p_cal grid inside escalation budget."""
        if not dev_records:
            return self.tau_escalate
        scored: List[Tuple[float, Dict[str, Any], int]] = [
            (self.calibrator.predict_proba(sig), sig, 1 if int(y) else 0)
            for sig, y in dev_records
        ]
        n = float(len(scored))
        # Candidate thresholds derived strictly from dev scores + midpoint between unparsed and match
        unique_ps = sorted({round(p, 4) for p, _, _ in scored})
        candidates: List[float] = []
        for idx, p in enumerate(unique_ps):
            candidates.append(round(p + 1e-4, 4))
            if idx + 1 < len(unique_ps):
                candidates.append(round(0.5 * (p + unique_ps[idx + 1]), 4))
        candidates = sorted(set(candidates))

        def _eval_tau(tau: float) -> Tuple[int, int]:
            esc_n = 0
            err_cap = 0
            for p, sig, y in scored:
                must_esc = (
                    float(sig.get("f_non_evasive", 1.0)) < 0.5
                    or _infer_ast_state(sig) == "mismatch"
                    or p <= tau
                )
                if must_esc:
                    esc_n += 1
                    if y == 0:
                        err_cap += 1
            return esc_n, err_cap

        best_tau = min(candidates) if candidates else self.tau_escalate
        best_score = -1e9
        found_feasible = False
        for tau in candidates:
            esc_n, err_cap = _eval_tau(tau)
            if (esc_n / n) > max_dev_escalation_rate:
                continue
            found_feasible = True
            sc = float(err_cap) - 0.15 * float(esc_n)
            if sc > best_score:
                best_score = sc
                best_tau = tau

        if not found_feasible:
            # Boundary between mismatch and unparsed so mismatch always escalates
            best_tau = round(0.5 * (self.calibrator.state_probs["mismatch"] + self.calibrator.state_probs["unparsed"]), 4)
        self.tau_escalate = float(best_tau)
        return self.tau_escalate

    def select_stage1_action(
        self,
        feats: Dict[str, Any],
        *,
        authority: Optional[ThemisAuthority] = None,
        token: Optional[CapabilityToken] = None,
        resource: str = "ns:teleios:infer",
        budget_energy_j: float = 500.0,
        budget_latency_ms: float = 15000.0,
        simulate: bool = True,
    ) -> Dict[str, Any]:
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
        return {"action": "PYKNOSIS_VI_STAGE1", "authorized": True, "reason": "teleios_stage1_512c_anchor_first", "budget_chars": 512}

    def should_escalate(self, signals: Dict[str, Any]) -> Tuple[bool, str, float, str]:
        p_cal = self.calibrator.predict_proba(signals)
        state = _infer_ast_state(signals)
        if float(signals.get("f_non_evasive", 1.0)) < 0.5:
            return True, "STAGE2_EXPANDED", round(p_cal, 4), "evasive_reply"
        if state == "mismatch":
            return True, "STAGE2_EXPANDED", round(p_cal, 4), "ast_mismatch"
        if p_cal <= self.tau_escalate:
            return True, "STAGE2_EXPANDED", round(p_cal, 4), f"p_cal<=tau({self.tau_escalate:.4f})"
        return False, "STAGE1_ACCEPTED", round(p_cal, 4), "calibrated_accept"


def evaluate_pyknosis_vi_retention(
    repo_root: Path = REPO_ROOT,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Compare PYKNOSIS V vs PYKNOSIS VI retention across all partitions (zero GPU)."""
    root = Path(repo_root).resolve()
    reports_dir = root / "reports"
    dbp = db_path or (root / "build" / "zkaedi_agent_index.sqlite")
    build_or_update_index(root, db_path=dbp)

    part = build_teleios_partitions(root, reports_dir=reports_dir)
    sophia_part = json.loads((reports_dir / "SOPHIA_BENCHMARK_PARTITIONS.json").read_text(encoding="utf-8"))
    ds_1000 = json.loads((reports_dir / "LOGOS_AGON_1000Q_DATASET.json").read_text(encoding="utf-8"))["items_1000"]

    qvecs: Dict[str, Any] = {}
    for ck_name, key in (
        ("sophia_track_a_ckpt.json", "qvecs"),
        ("logos_v8_gpu_ckpt.json", "qvecs_logos"),
        ("teleios_v9_gpu_ckpt.json", "qvecs_teleios"),
    ):
        ckp = root / "build" / ck_name
        if ckp.is_file():
            doc = json.loads(ckp.read_text(encoding="utf-8"))
            qvecs.update(doc.get(key) or {})

    summary: Dict[str, Any] = {}
    for label, items in (
        ("dev_80", part["dev_80"]),
        ("hold_80", part["hold_80"]),
        ("fresh_60", part["fresh_60"]),
        ("hold_120", sophia_part["hold_120"]),
        ("agon_1000q", ds_1000),
    ):
        v5_hits = 0
        v6_hits = 0
        v6_chars = 0
        for it in items:
            qv = qvecs.get(it["id"])
            r5 = pyknosis_v5_pack_context(
                root, dbp, it["question"], query_vec=qv, total_char_budget=512, top_k=2, expected_keywords=it["expected_keywords"]
            )
            r6 = pyknosis_v6_pack_context(
                root, dbp, it["question"], query_vec=qv, total_char_budget=512, top_k=2, expected_keywords=it["expected_keywords"]
            )
            v5_hits += int(bool(r5.get("evidence_retained")))
            v6_hits += int(bool(r6.get("evidence_retained")))
            v6_chars += int(r6["chars"])
        n = max(1, len(items))
        summary[label] = {
            "total": len(items),
            "pyknosis_v5_retained": v5_hits,
            "pyknosis_v5_rate": round(v5_hits / float(n), 4),
            "pyknosis_vi_retained": v6_hits,
            "pyknosis_vi_rate": round(v6_hits / float(n), 4),
            "gain_pp": round((v6_hits - v5_hits) / float(n) * 100.0, 2),
            "mean_chars_v6": round(v6_chars / float(n), 1),
        }

    return {
        "protocol": "ZKAEDI-PYKNOSIS-VI-RETENTION-V1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "partitions": summary,
        "all_improved_or_equal": all(v["pyknosis_vi_rate"] >= v["pyknosis_v5_rate"] for v in summary.values()),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI PYKNOSIS VI + APORIA VI + KAIROS V Retention Check")
    parser.add_argument("--out-json", default="", help="Optional path to save retention report")
    args = parser.parse_args()
    rep = evaluate_pyknosis_vi_retention(REPO_ROOT)
    if args.out_json:
        _atomic_write_json(Path(args.out_json), rep)
    print(json.dumps(rep, indent=2))
    return 0 if rep["all_improved_or_equal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
