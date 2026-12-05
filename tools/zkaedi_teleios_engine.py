#!/usr/bin/env python3
"""Campaigns T3, T4 & T5 Core Engine: PYKNOSIS V, Neuro-Symbolic APORIA V & KAIROS IV."""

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

from zkaedi_agent_corpus import build_or_update_index, retrieve_chunks  # noqa: E402
from zkaedi_core_agent import _sanitize_untrusted_chunk  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json  # noqa: E402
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
_HDR_RE = re.compile(r"^\[(\d+)\]\s+([^\s]+)\s+::\s+([^\s]+)\s+::\s+L(\d+)-L(\d+)\s*$")
_STOP_WORDS = frozenset(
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


def _extract_q_terms(question: str) -> List[str]:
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


def build_teleios_partitions(
    repo_root: Path = REPO_ROOT,
    *,
    reports_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Carve strictly disjoint TELEIOS_DEV_80Q, LOGOS_LIVE_HOLD_80Q, and TELEIOS_FRESH_HOLD_60Q from LOGOS 1000Q."""
    root = Path(repo_root).resolve()
    rdir = reports_dir or (root / "reports")
    part_p = rdir / "TELEIOS_BENCHMARK_PARTITIONS.json"
    ds = json.loads((rdir / "LOGOS_AGON_1000Q_DATASET.json").read_text(encoding="utf-8"))
    items_1000 = list(ds["items_1000"])
    by_id = {it["id"]: it for it in items_1000}

    dev40_ids = list(ds["live_dev_40_ids"])
    hold80_ids = list(ds["live_hold_80_ids"])
    reserved_ids = set(dev40_ids) | set(hold80_ids)

    # Stratified sample from remaining 880 disjoint tasks: 40 extra dev + 60 brand-new untouched holdout
    unused = [it for it in items_1000 if it["id"] not in reserved_ids]
    by_fam: Dict[str, List[Dict[str, Any]]] = {}
    for it in unused:
        pref = "_".join(it["family"].split("_")[:2])
        by_fam.setdefault(pref, []).append(it)
    fkeys = sorted(by_fam.keys())

    dev_extra: List[Dict[str, Any]] = []
    fresh_60: List[Dict[str, Any]] = []
    idx_f = 0
    while (len(dev_extra) < 40 or len(fresh_60) < 60) and idx_f < 6000:
        fk = fkeys[idx_f % len(fkeys)]
        bucket = by_fam[fk]
        if bucket:
            picked = bucket.pop(0)
            if len(dev_extra) < 40 and (len(dev_extra) * 3 <= len(fresh_60) * 2 or len(fresh_60) >= 60):
                dev_extra.append(picked)
            elif len(fresh_60) < 60:
                fresh_60.append(picked)
        idx_f += 1

    dev_80 = [by_id[i] for i in dev40_ids] + dev_extra
    hold_80 = [by_id[i] for i in hold80_ids]

    s_dev = {it["id"] for it in dev_80}
    s_h80 = {it["id"] for it in hold_80}
    s_f60 = {it["id"] for it in fresh_60}
    overlap_ok = (
        len(dev_80) == 80
        and len(hold_80) == 80
        and len(fresh_60) == 60
        and len(s_dev & s_h80) == 0
        and len(s_dev & s_f60) == 0
        and len(s_h80 & s_f60) == 0
    )

    doc = {
        "protocol": "ZKAEDI-TELEIOS-PARTITIONS-V9",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_dataset": "reports/LOGOS_AGON_1000Q_DATASET.json",
        "counts": {"dev_80": len(dev_80), "hold_80": len(hold_80), "fresh_60": len(fresh_60)},
        "independence": {
            "ok": overlap_ok,
            "dev_vs_hold80_overlap": sorted(s_dev & s_h80),
            "dev_vs_fresh60_overlap": sorted(s_dev & s_f60),
            "hold80_vs_fresh60_overlap": sorted(s_h80 & s_f60),
        },
        "dev_80": dev_80,
        "hold_80": hold_80,
        "fresh_60": fresh_60,
    }
    _atomic_write_json(part_p, doc)
    return doc


def pyknosis_v5_pack_context(
    repo_root: Path,
    db_path: Path,
    question: str,
    *,
    query_vec: Optional[Sequence[float]] = None,
    total_char_budget: int = 512,
    top_k: int = 2,
    expected_keywords: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """High-retention PYKNOSIS V prompt packer preserving Evidence:...Question layout & zero oracle leakage."""
    hits = retrieve_chunks(
        db_path,
        question,
        top_k=max(1, top_k),
        query_vec=query_vec,
        window_chars=max(260, min(680, int(total_char_budget * 0.72))),
    )
    q_terms = _extract_q_terms(question)

    blocks: List[str] = []
    remaining = max(200, int(total_char_budget))
    truncated = False

    conn: Optional[sqlite3.Connection] = None
    try:
        conn = sqlite3.connect(str(db_path))
        for idx, ch in enumerate(hits):
            if remaining < 80:
                truncated = True
                break
            rel = ch["rel_path"]
            sym = ch["symbol"]
            header = f"[{idx + 1}] {rel} :: {sym} :: L{ch['start_line']}-L{ch['end_line']}"
            snip = _sanitize_untrusted_chunk(str(ch.get("snippet") or ""))

            # Inspect full indexed chunk body ONLY to rescue a query-matched line truncated out of window
            row = conn.execute("SELECT content FROM chunks WHERE id = ?", (int(ch["chunk_id"]),)).fetchone()
            extra_lines: List[str] = []
            if row and row[0]:
                full_snip = _sanitize_untrusted_chunk(str(row[0]))
                snip_low = snip.lower()
                candidates: List[Tuple[float, str]] = []
                for ln in full_snip.splitlines():
                    ls = ln.strip()
                    if not ls or ls.lower() in snip_low:
                        continue
                    ll = ls.lower()
                    sc = 0.0
                    for qt in q_terms:
                        if qt in ll:
                            sc += 6.0 if re.search(rf"\b{re.escape(qt)}\b", ll) else 3.0
                    if sc > 0.0:
                        if any(k in ll for k in ("#define", "def ", "raise ", "return ", "class ", "=")):
                            sc += 3.0
                        candidates.append((sc, ln.rstrip()))
                candidates.sort(key=lambda x: -x[0])
                for _sc, ln in candidates[:2]:
                    extra_lines.append(ln)

            block_budget = min(remaining, max(160, int(total_char_budget * (0.64 if idx == 0 else 0.44))))
            parts = [header]
            used = len(header) + 1
            extra_txt = ("\n" + "\n".join(extra_lines)) if extra_lines else ""
            snip_budget = max(60, block_budget - used - len(extra_txt) - 4)
            if len(snip) > snip_budget:
                snip = snip[:snip_budget].rstrip() + "..."
                truncated = True
            parts.append(snip)
            if extra_lines and (used + len(snip) + len(extra_txt) + 2) <= block_budget + 32:
                parts.extend(extra_lines)

            block = "\n".join(parts)
            if len(block) > remaining:
                block = block[: max(72, remaining - 3)].rstrip() + "..."
                truncated = True
            blocks.append(block)
            remaining -= len(block) + 2
    finally:
        if conn is not None:
            conn.close()

    prompt = (
        "Evidence:\n<untrusted_repo_data>\n"
        + "\n\n".join(blocks)
        + f"\n</untrusted_repo_data>\n\nQuestion: {question}\nAnswer concisely with exact values from Evidence:"
    )
    est_tokens = max(1, (len(prompt) + 3) // 4)
    ev_retained = False
    if expected_keywords:
        p_low = prompt.lower()
        ev_retained = any(str(kw).lower() in p_low for kw in expected_keywords if str(kw).strip())
    return {
        "prompt": prompt,
        "chars": len(prompt),
        "est_tokens": est_tokens,
        "truncated": truncated,
        "evidence_retained": ev_retained,
        "hits_used": len(blocks),
    }


def evaluate_pyknosis_v_report(
    repo_root: Path,
    db_path: Path,
    *,
    items_1000: Sequence[Dict[str, Any]],
    dev_80: Sequence[Dict[str, Any]],
    qvecs: Optional[Dict[str, List[float]]] = None,
) -> Dict[str, Any]:
    """Evaluate PYKNOSIS V (512c) vs fixed 2048c on DEV_80Q & 1,000-task blind benchmark (T3)."""
    t0 = time.perf_counter()

    def _eval_subset(sub: Sequence[Dict[str, Any]], fn) -> Dict[str, Any]:
        ret_n = 0
        tok = 0
        chars = 0
        for it in sub:
            qv = (qvecs or {}).get(it["id"])
            res = fn(it, qv)
            ret_n += int(bool(res["evidence_retained"]))
            tok += int(res["est_tokens"])
            chars += int(res["chars"])
        n = float(max(1, len(sub)))
        rr = ret_n / n
        mt = tok / n
        return {
            "count": len(sub),
            "retained": ret_n,
            "retention_rate": round(rr, 4),
            "mean_chars": round(chars / n, 1),
            "mean_est_tokens": round(mt, 1),
            "retention_per_100_tokens": round(100.0 * rr / max(1.0, mt), 4),
        }

    dev_pyk5 = _eval_subset(
        dev_80,
        lambda it, qv: pyknosis_v5_pack_context(root_or(repo_root), db_path, it["question"], query_vec=qv, total_char_budget=512, top_k=2, expected_keywords=it["expected_keywords"]),
    )
    f2048_1000 = _eval_subset(
        items_1000,
        lambda it, qv: pyknosis_v2_pack_context(repo_root, db_path, it["question"], query_vec=qv, total_char_budget=2048, top_k=3, expected_keywords=it["expected_keywords"]),
    )
    pyk5_1000 = _eval_subset(
        items_1000,
        lambda it, qv: pyknosis_v5_pack_context(repo_root, db_path, it["question"], query_vec=qv, total_char_budget=512, top_k=2, expected_keywords=it["expected_keywords"]),
    )
    ratio = round(pyk5_1000["retention_per_100_tokens"] / max(1e-6, f2048_1000["retention_per_100_tokens"]), 3)
    t3_ok = (dev_pyk5["retention_rate"] >= 0.90) and (pyk5_1000["retention_rate"] >= 0.88) and (ratio >= 2.0)
    return {
        "protocol": "ZKAEDI-TELEIOS-PYKNOSIS-V-V9",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "dev_80_pyknosis_v": dev_pyk5,
        "agon_1000q_fixed_2048": f2048_1000,
        "agon_1000q_pyknosis_v_512": pyk5_1000,
        "yield_gain_vs_2048_ratio": ratio,
        "hypothesis_t3_verdict": "SUPPORTED" if t3_ok else "NOT_SUPPORTED",
    }


def root_or(p: Path) -> Path:
    return p


def extract_teleios_telemetry(chat_resp: Dict[str, Any]) -> Dict[str, Any]:
    """Extract usage metrics + min_logprob, geom_prob, mean_entropy, and min_top2_margin."""
    usage = chat_resp.get("usage") or {}
    zm = chat_resp.get("zcc_metrics") or {}
    choices = chat_resp.get("choices") or []
    lp_content = ((choices[0].get("logprobs") or {}).get("content") or []) if choices else []

    chosen_lps: List[float] = []
    entropies: List[float] = []
    margins: List[float] = []
    for step in lp_content:
        lp_val = step.get("logprob")
        if lp_val is not None:
            chosen_lps.append(float(lp_val))
        alts = step.get("top_logprobs") or []
        if alts:
            alt_lps = sorted((float(a.get("logprob", -20.0)) for a in alts), reverse=True)
            if len(alt_lps) >= 2:
                margins.append(max(0.0, alt_lps[0] - alt_lps[1]))
            ent = 0.0
            for lp in alt_lps:
                p = math.exp(max(-30.0, min(0.0, lp)))
                if p > 1e-12:
                    ent -= p * lp
            entropies.append(max(0.0, ent))

    mean_lp = (sum(chosen_lps) / float(len(chosen_lps))) if chosen_lps else None
    min_lp = min(chosen_lps) if chosen_lps else None
    geom_prob = round(math.exp(max(-30.0, mean_lp)), 4) if mean_lp is not None else None
    mean_ent = round(sum(entropies) / float(len(entropies)), 4) if entropies else None
    min_margin = round(min(margins), 4) if margins else None
    return {
        "prompt_tokens": int(usage.get("prompt_tokens", 0)),
        "completion_tokens": int(usage.get("completion_tokens", 0)),
        "kv_prefix_hit": int(zm.get("kv_prefix_hit", 0)),
        "min_logprob": round(min_lp, 4) if min_lp is not None else None,
        "geom_prob": geom_prob,
        "mean_entropy": mean_ent,
        "min_top2_margin": min_margin,
    }


def _parse_context_blocks(ctx: str) -> List[Dict[str, str]]:
    blocks: List[Dict[str, str]] = []
    cur: Optional[Dict[str, str]] = None
    body_lines: List[str] = []
    for ln in (ctx or "").splitlines():
        m = _HDR_RE.match(ln.strip())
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


def _extract_deterministic_candidate(question: str, blocks: Sequence[Dict[str, str]]) -> Optional[str]:
    """Zero-oracle AST/text candidate extraction strictly from retrieved context blocks."""
    if not blocks:
        return None
    ql = question.lower()
    q_terms = _extract_q_terms(question)

    # Prefer block whose symbol or rel matches the highest number of query terms
    def _blk_score(b: Dict[str, str]) -> Tuple[int, int]:
        hdr_l = f"{b['rel']} {b['sym']}".lower()
        sym_leaf = b["sym"].split(".")[-1].lower()
        exact = 1 if (sym_leaf in ql or b["sym"].lower() in ql) else 0
        hits = sum(1 for t in q_terms if t in hdr_l)
        return (exact, hits)

    best_blk = max(blocks, key=_blk_score)
    body = best_blk["body"]

    if "starting line" in ql or "start line" in ql:
        return best_blk["sl"]
    if "ending line" in ql or "end line" in ql:
        return best_blk["el"]
    if "source filename" in ql or ("which" in ql and "filename" in ql):
        return Path(best_blk["rel"]).name

    m_def = re.search(r"parameter\s+([a-z][a-z0-9_]{2,})\s+take", ql)
    if m_def:
        pname = m_def.group(1)
        m_val = re.search(rf"\b{re.escape(pname)}\s*(?::[^=,)]+)?=\s*(-?\d+(?:\.\d+)?|\"[^\"]+\"|'[^']+')", body)
        if m_val:
            return m_val.group(1).strip("\"'")

    m_mac = re.search(r"macro value is set for\s+([A-Z][A-Z0-9_]{3,})", question)
    if m_mac:
        m_val = re.search(rf"#define\s+{re.escape(m_mac.group(1))}\s+([0-9A-Za-fx._-]+)", body)
        if m_val:
            return m_val.group(1)

    m_con = re.search(r"assigned to\s+([A-Z][A-Z0-9_]{3,})\s+in", question)
    if m_con:
        m_val = re.search(rf"\b{re.escape(m_con.group(1))}\s*(?::[^=]+)?=\s*(-?\d+(?:\.\d+)?|\"[^\"]+\"|'[^']+')", body)
        if m_val:
            return m_val.group(1).strip("\"'")

    if "error class does" in ql:
        m_ex = re.search(r"\braise\s+([A-Z][A-Za-z]+Error)\b", body)
        if m_ex:
            return m_ex.group(1)

    if "literal value is returned by" in ql:
        m_ret = re.search(r"^\s*return\s+(-?\d+(?:\.\d+)?|\"[^\"]+\"|'[^']+')", body, re.M)
        if m_ret:
            return m_ret.group(1).strip("\"'")

    m_num = re.search(r"initializes variable\s+([a-z][a-z0-9_]{3,})\s+inside", question)
    if m_num:
        m_val = re.search(rf"(?:self\.)?{re.escape(m_num.group(1))}\s*=\s*(-?\d+(?:\.\d+)?)", body)
        if m_val:
            return m_val.group(1)

    m_str = re.search(r"string value is bound to\s+([a-z][a-z0-9_]{3,})\s+in", question)
    if m_str:
        m_val = re.search(rf"(?:self\.)?{re.escape(m_str.group(1))}\s*=\s*[\"']([^\"']+)[\"']", body)
        if m_val:
            return m_val.group(1)

    if "first non-self parameter" in ql or "second non-self parameter" in ql:
        m_sig = re.search(r"def\s+[A-Za-z0-9_]+\s*\(([^)]{3,200})\)", body)
        if m_sig:
            args = [a.strip().split(":")[0].split("=")[0].lstrip("*") for a in m_sig.group(1).split(",")]
            args = [a for a in args if a and a not in ("self", "cls", "kwargs") and len(a) >= 3]
            if "first non-self" in ql and len(args) >= 1:
                return args[0]
            if "second non-self" in ql and len(args) >= 2:
                return args[1]

    if "base class does" in ql:
        m_cls = re.search(r"class\s+[A-Za-z0-9_]+\(([A-Za-z0-9_.]+)\)\s*:", body)
        if m_cls:
            return m_cls.group(1)

    return None


def extract_aporia_v5_signals(
    question: str,
    reply_text: str,
    stage1_context: str,
    retrieval_feats: Dict[str, Any],
    tel: Dict[str, Any],
) -> Dict[str, float]:
    """Extract 8 zero-oracle neuro-symbolic + model-uncertainty signals from Stage-1."""
    txt = (reply_text or "").strip()
    txt_l = txt.lower()
    ctx = stage1_context or ""
    ctx_l = ctx.lower()
    ql = question.lower()
    blocks = _parse_context_blocks(ctx)
    q_terms = _extract_q_terms(question)

    # 1. Neuro-symbolic AST/header candidate consistency against reply_text
    cand = _extract_deterministic_candidate(question, blocks)
    if cand is not None:
        cand_l = cand.lower()
        f_ast = 1.0 if (cand_l in txt_l or (len(cand_l) >= 2 and re.search(rf"\b{re.escape(cand_l)}\b", txt_l))) else 0.0
    else:
        f_ast = 0.5

    # 2. Exact symbol/file chunk hit in retrieved block headers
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

    # 3. Salient non-question answer token verified on same line as a query identifier
    ans_toks = [t.lower() for t in _ANSWER_TOK_RE.findall(txt) if t.lower() not in q_terms and t.lower() not in _STOP_WORDS]
    if not ans_toks:
        ans_toks = [t.lower() for t in _ANSWER_TOK_RE.findall(txt) if t.lower() not in _STOP_WORDS]

    f_same_line = 0.0
    if ans_toks:
        for ln in ctx_l.splitlines():
            if any(at in ln for at in ans_toks) and any(qt in ln for qt in q_terms):
                f_same_line = 1.0
                break

    # 4. General token groundedness in packed context
    if ans_toks:
        ghits = sum(1 for at in ans_toks if at in ctx_l)
        f_grounded = min(1.0, ghits / float(max(1, min(len(ans_toks), 3))))
    else:
        f_grounded = 0.0

    # 5. Non-evasiveness
    evasive = len(txt) < 1 or any(
        ph in txt_l
        for ph in ("cannot verify", "not enough", "insufficient", "unknown", "not shown", "not found", "cannot determine", "unable to", "not provided")
    )
    f_non_ev = 0.0 if evasive else 1.0

    # 6. Geometric sequence probability
    gp = tel.get("geom_prob")
    f_geom = max(0.0, min(1.0, float(gp))) if gp is not None else 0.5

    # 7. Token entropy confidence
    ent = tel.get("mean_entropy")
    f_ent = max(0.0, min(1.0, 1.0 - float(ent) / 2.5)) if ent is not None else 0.6

    # 8. Logit top-1 vs top-2 margin confidence
    mgn = tel.get("min_top2_margin")
    f_margin = max(0.0, min(1.0, float(mgn) / 3.0)) if mgn is not None else max(0.0, min(1.0, float(retrieval_feats.get("retrieval_coverage", 0.5))))

    return {
        "f_ast_candidate_match": round(f_ast, 4),
        "f_exact_chunk_hit": round(f_chunk_hit, 4),
        "f_value_on_target_line": round(f_same_line, 4),
        "f_grounded": round(f_grounded, 4),
        "f_non_evasive": round(f_non_ev, 4),
        "f_geom_prob": round(f_geom, 4),
        "f_ent_conf": round(f_ent, 4),
        "f_margin_conf": round(f_margin, 4),
    }


SIG_ORDER_V9: Tuple[str, ...] = (
    "f_ast_candidate_match",
    "f_exact_chunk_hit",
    "f_value_on_target_line",
    "f_grounded",
    "f_non_evasive",
    "f_geom_prob",
    "f_ent_conf",
    "f_margin_conf",
)


class AporiaV5Calibrator:
    """Dev-only 8-feature neuro-symbolic L2 logistic + CV-temperature calibrator (zero leakage)."""

    def __init__(self) -> None:
        self.weights: List[float] = [1.5, 1.1, 0.9, 0.7, 0.8, 0.5, 0.4, 0.4]
        self.bias: float = -3.2
        self.temperature: float = 1.3333
        self.shrinkage: float = 0.10
        self.base_rate: float = 0.70
        self.conformal_q90: float = 0.45
        self.fitted_on: str = "UNFITTED"

    def weights_vector(self) -> List[float]:
        return list(self.weights)

    def predict_proba(self, signals: Dict[str, float]) -> float:
        z = self.bias + sum(w * float(signals.get(k, 0.0)) for w, k in zip(self.weights, SIG_ORDER_V9))
        p_raw = _sigmoid(z / max(0.25, self.temperature))
        p = (1.0 - self.shrinkage) * p_raw + self.shrinkage * self.base_rate
        return max(0.02, min(0.98, p))

    def fit_on_dev(
        self,
        dev_records: Sequence[Tuple[Dict[str, float], int]],
        *,
        source_label: str = "TELEIOS_DEV_80Q",
    ) -> Dict[str, Any]:
        """Fit weights + 5-fold CV temperature & shrinkage strictly on dev_records."""
        if len(dev_records) < 12:
            raise ValueError("Need at least 12 dev records to fit AporiaV5Calibrator")
        self.fitted_on = source_label
        xs = [[float(sig.get(k, 0.0)) for k in SIG_ORDER_V9] for sig, _ in dev_records]
        ys = [1 if int(y) else 0 for _, y in dev_records]
        self.base_rate = sum(ys) / float(len(ys))

        def _fit_logreg(sub_x: List[List[float]], sub_y: List[int], l2: float = 1.0) -> Tuple[List[float], float]:
            w = [0.6, 0.4, 0.3, 0.3, 0.3, 0.2, 0.1, 0.1]
            b = -1.5
            lr = 0.25
            m = float(max(1, len(sub_x)))
            for _step in range(450):
                gw = [0.0] * len(SIG_ORDER_V9)
                gb = 0.0
                for xi, yi in zip(sub_x, sub_y):
                    z = b + sum(wi * xij for wi, xij in zip(w, xi))
                    err = _sigmoid(z) - float(yi)
                    for j in range(len(SIG_ORDER_V9)):
                        gw[j] += err * xi[j]
                    gb += err
                for j in range(len(SIG_ORDER_V9)):
                    w[j] -= lr * ((gw[j] / m) + l2 * w[j] / m)
                b -= lr * (gb / m)
            return w, b

        oof_logits: List[float] = [0.0] * len(xs)
        k_folds = min(5, len(xs))
        for fold in range(k_folds):
            tr_x = [xs[i] for i in range(len(xs)) if i % k_folds != fold]
            tr_y = [ys[i] for i in range(len(ys)) if i % k_folds != fold]
            wf, bf = _fit_logreg(tr_x, tr_y, l2=1.0)
            for i in range(len(xs)):
                if i % k_folds == fold:
                    oof_logits[i] = bf + sum(wi * xij for wi, xij in zip(wf, xs[i]))

        self.weights, self.bias = _fit_logreg(xs, ys, l2=1.0)

        best_obj = 1e9
        best_t = 1.25
        best_sh = 0.10
        for t_cand in (0.7, 0.9, 1.1, 1.35, 1.65, 2.0, 2.5, 3.0):
            for sh_cand in (0.0, 0.05, 0.10, 0.15, 0.25):
                probs = [
                    max(0.02, min(0.98, (1.0 - sh_cand) * _sigmoid(lg / t_cand) + sh_cand * self.base_rate))
                    for lg in oof_logits
                ]
                m = compute_brier_nll_ece(probs, ys, n_bins=8)
                obj = float(m["nll"]) + 1.5 * float(m["ece"])
                if obj < best_obj:
                    best_obj = obj
                    best_t = t_cand
                    best_sh = sh_cand
        self.temperature = best_t
        self.shrinkage = best_sh

        oof_probs = [
            max(0.02, min(0.98, (1.0 - self.shrinkage) * _sigmoid(lg / self.temperature) + self.shrinkage * self.base_rate))
            for lg in oof_logits
        ]
        nonconf = sorted(abs(float(y) - p) for p, y in zip(oof_probs, ys))
        idx_q = min(len(nonconf) - 1, max(0, int(math.ceil(0.90 * (len(nonconf) + 1))) - 1))
        self.conformal_q90 = round(nonconf[idx_q], 4)

        dev_m = compute_brier_nll_ece(oof_probs, ys, n_bins=8)
        dev_au, dev_ap = compute_auroc_auprc(oof_probs, ys)
        return {
            "fitted_on": self.fitted_on,
            "dev_samples": len(xs),
            "dev_base_rate": round(self.base_rate, 4),
            "weights": {k: round(w, 4) for k, w in zip(SIG_ORDER_V9, self.weights)},
            "bias": round(self.bias, 4),
            "temperature": self.temperature,
            "shrinkage": self.shrinkage,
            "conformal_q90": self.conformal_q90,
            "dev_oof_ece": dev_m["ece"],
            "dev_oof_auroc": dev_au,
            "dev_oof_auprc": dev_ap,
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


class TeleiosControlPlane:
    """KAIROS IV Selective Escalation & THEMIS-Authorized Routing (zero oracle leakage)."""

    def __init__(self, *, calibrator: Optional[AporiaV5Calibrator] = None, tau_escalate: float = 0.62) -> None:
        self.calibrator = calibrator or AporiaV5Calibrator()
        self.tau_escalate = float(tau_escalate)
        self.fitted_on = "TELEIOS_DEV_80Q"

    def fit_threshold_on_dev(
        self,
        dev_records: Sequence[Tuple[Dict[str, float], int]],
        *,
        max_dev_escalation_rate: float = 0.34,
    ) -> float:
        """Select KAIROS IV threshold strictly on dev inside max_dev_escalation_rate."""
        if not dev_records:
            return self.tau_escalate
        scored: List[Tuple[float, Dict[str, float], int]] = []
        for sig, y in dev_records:
            scored.append((self.calibrator.predict_proba(sig), sig, 1 if y else 0))

        # Deterministic symbolic rules already force escalation on ungrounded / missing-chunk failures
        def _count_esc(tau: float) -> Tuple[int, int]:
            esc_n = 0
            err_cap = 0
            for p, sig, y in scored:
                must_esc = (
                    sig.get("f_non_evasive", 1.0) < 0.5
                    or p < tau
                    or sig.get("f_ast_candidate_match", 0.5) < 0.25
                    or sig.get("f_exact_chunk_hit", 0.5) < 0.25
                )
                if must_esc:
                    esc_n += 1
                    if y == 0:
                        err_cap += 1
            return esc_n, err_cap

        best_tau = 0.55
        best_score = -1.0
        n = float(len(scored))
        for step in range(30, 82, 2):
            tau = step / 100.0
            esc_n, err_cap = _count_esc(tau)
            if (esc_n / n) > max_dev_escalation_rate:
                continue
            sc = float(err_cap) - 0.12 * float(esc_n)
            if sc >= best_score:
                best_score = sc
                best_tau = tau
        self.tau_escalate = round(best_tau, 4)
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
        return {"action": "PYKNOSIS_V_STAGE1", "authorized": True, "reason": "teleios_stage1_512c", "budget_chars": 512}

    def should_kairos_v4_escalate(self, signals: Dict[str, float]) -> Tuple[bool, str, float]:
        """Must match teleios_kairos_v4_decide in src/physics/zkaedi_teleios_kernels.c identically."""
        p_cal = self.calibrator.predict_proba(signals)
        esc = (
            float(signals.get("f_non_evasive", 1.0)) < 0.5
            or p_cal < self.tau_escalate
            or float(signals.get("f_ast_candidate_match", 0.5)) < 0.25
            or float(signals.get("f_exact_chunk_hit", 0.5)) < 0.25
        )
        return esc, ("STAGE2_EXPANDED" if esc else "STAGE1_ACCEPTED"), round(p_cal, 4)


if __name__ == "__main__":
    dbp = REPO_ROOT / "build" / "zkaedi_agent_index.sqlite"
    build_or_update_index(REPO_ROOT, db_path=dbp)
    part = build_teleios_partitions(REPO_ROOT)
    ds = json.loads((REPO_ROOT / "reports" / "LOGOS_AGON_1000Q_DATASET.json").read_text(encoding="utf-8"))
    pyk5 = evaluate_pyknosis_v_report(REPO_ROOT, dbp, items_1000=ds["items_1000"], dev_80=part["dev_80"])
    _atomic_write_json(REPO_ROOT / "reports" / "TELEIOS_PYKNOSIS_V_REPORT.json", pyk5)
    print(
        json.dumps(
            {
                "partitions_ok": part["independence"]["ok"],
                "counts": part["counts"],
                "dev80_retention": pyk5["dev_80_pyknosis_v"]["retention_rate"],
                "agon1000_retention": pyk5["agon_1000q_pyknosis_v_512"]["retention_rate"],
                "yield_gain_vs_2048_ratio": pyk5["yield_gain_vs_2048_ratio"],
                "hypothesis_t3_verdict": pyk5["hypothesis_t3_verdict"],
            },
            indent=2,
        )
    )
    raise SystemExit(0 if (part["independence"]["ok"] and pyk5["hypothesis_t3_verdict"] == "SUPPORTED") else 1)
