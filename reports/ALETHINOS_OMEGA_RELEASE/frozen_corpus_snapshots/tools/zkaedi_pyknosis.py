#!/usr/bin/env python3
"""Campaign II (PYKNOSIS): AST Complete-Unit, Dependency-Expanded, Deduplicated Context Compression."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
for _p in (str(TOOLS_DIR),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from zkaedi_agent_corpus import retrieve_chunks  # noqa: E402
from zkaedi_core_agent import _sanitize_untrusted_chunk  # noqa: E402
from zkaedi_henosis_grand import HENOSIS_NEW_HOLDOUT_30Q, verify_holdout_independence  # noqa: E402

_CONST_REF_RE = re.compile(r"\b([A-Z][A-Z0-9_]{2,})\b")
_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_.]*|-?\d+(?:\.\d+)?f?|0x[0-9a-fA-F]+")


def pyknosis_extract_complete_unit(repo_root: Path, chunk: Dict[str, Any]) -> Tuple[str, int]:
    """Return (complete_unit_source, start_line_1idx) for Python AST unit or C99/text block."""
    rel = str(chunk.get("rel_path", ""))
    src_path = Path(repo_root).resolve() / rel
    if not src_path.is_file():
        return str(chunk.get("snippet", "")), int(chunk.get("start_line", 1))

    raw = src_path.read_text(encoding="utf-8", errors="replace")
    lines = raw.splitlines()
    start_hint = max(1, int(chunk.get("start_line", 1)))
    end_hint = max(start_hint, int(chunk.get("end_line", start_hint + 20)))
    sym = str(chunk.get("symbol", ""))

    if rel.endswith(".py"):
        try:
            tree = ast.parse(raw, filename=rel)
            parts = sym.split(".")
            best_node: Optional[ast.AST] = None
            if len(parts) == 2:
                cls_name, m_name = parts
                for node in ast.walk(tree):
                    if isinstance(node, ast.ClassDef) and node.name == cls_name:
                        for sub in node.body:
                            if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and sub.name == m_name:
                                best_node = sub
                                break
            else:
                leaf = parts[-1]
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and getattr(node, "name", "") == leaf:
                        if best_node is None or abs(node.lineno - start_hint) < abs(getattr(best_node, "lineno", 0) - start_hint):
                            best_node = node
            if best_node is not None and hasattr(best_node, "lineno"):
                s0 = max(1, int(best_node.lineno))
                e0 = min(len(lines), int(getattr(best_node, "end_lineno", None) or (s0 + 60)))
                return "\n".join(lines[s0 - 1 : e0]), s0
        except SyntaxError:
            # Fall back deterministically to line-window slice on partial snippet files.
            return "\n".join(lines[max(0, start_hint - 1) : min(len(lines), end_hint)]), start_hint

    # C99 brace-balanced or hint slice
    s0 = max(1, start_hint)
    e0 = min(len(lines), max(end_hint, s0 + 40))
    if rel.endswith((".c", ".h")) and "{" in "\n".join(lines[s0 - 1 : min(len(lines), s0 + 5)]):
        depth = 0
        opened = False
        cur = s0 - 1
        while cur < len(lines) and cur < s0 + 120:
            ln = lines[cur]
            depth += ln.count("{") - ln.count("}")
            if "{" in ln:
                opened = True
            cur += 1
            if opened and depth <= 0:
                e0 = cur
                break
    return "\n".join(lines[s0 - 1 : e0]), s0


def pyknosis_expand_dependencies(
    repo_root: Path,
    chunk: Dict[str, Any],
    unit_text: str,
    *,
    max_dep_chars: int = 160,
) -> Tuple[str, int]:
    """Find same-file #define / UPPERCASE definitions referenced in unit_text."""
    rel = str(chunk.get("rel_path", ""))
    src_path = Path(repo_root).resolve() / rel
    if not src_path.is_file():
        return "", 0

    refs = list(dict.fromkeys(_CONST_REF_RE.findall(unit_text)))
    if not refs:
        return "", 0

    lines = src_path.read_text(encoding="utf-8", errors="replace").splitlines()
    found: List[str] = []
    for ref in refs[:10]:
        if re.search(rf"^(?:\s*#define\s+{re.escape(ref)}\b|\s*{re.escape(ref)}\s*=)", unit_text, re.M):
            continue
        pat_c = re.compile(rf"^\s*#define\s+{re.escape(ref)}\b.*")
        pat_py = re.compile(rf"^{re.escape(ref)}\s*(?::[^=]+)?=\s*.+")
        for ln in lines[:240]:
            if pat_c.match(ln) or pat_py.match(ln):
                s = " ".join(ln.strip().split())
                if s not in found:
                    found.append(s)
                break
    if not found:
        return "", 0

    joined = " | ".join(found)
    return (f"[DEPS] {joined}"[:max_dep_chars]), len(found)


def pyknosis_deduplicate_chunks(chunks: Sequence[Dict[str, Any]], *, top_k: int = 3) -> Tuple[List[Dict[str, Any]], int]:
    """Eliminate duplicate (rel_path, symbol) or >=50% overlapping line ranges."""
    kept: List[Dict[str, Any]] = []
    seen_keys: set[Tuple[str, str]] = set()
    removed = 0

    for ch in chunks:
        rel = str(ch.get("rel_path", ""))
        sym = str(ch.get("symbol", ""))
        s0 = int(ch.get("start_line", 1))
        e0 = max(s0, int(ch.get("end_line", s0)))
        key = (rel, sym)
        if key in seen_keys:
            removed += 1
            continue

        overlaps = False
        for kch in kept:
            if str(kch.get("rel_path", "")) != rel:
                continue
            ks = int(kch.get("start_line", 1))
            ke = max(ks, int(kch.get("end_line", ks)))
            inter = max(0, min(e0, ke) - max(s0, ks) + 1)
            span = max(1, min(e0 - s0 + 1, ke - ks + 1))
            if inter / float(span) >= 0.50:
                overlaps = True
                break
        if overlaps:
            removed += 1
            continue

        seen_keys.add(key)
        kept.append(dict(ch))
        if len(kept) >= top_k:
            break

    return kept, removed


def pyknosis_compress_unit(
    unit_text: str,
    query: str,
    *,
    char_budget: int,
    deps_line: str = "",
) -> str:
    """Query-conditioned lossless-line compressor retaining signature, query hits, returns, and order."""
    lines = [ln.rstrip() for ln in unit_text.splitlines() if ln.strip()]
    if not lines:
        return deps_line[:char_budget]

    q_tokens = {t.lower() for t in _IDENT_RE.findall(query) if len(t) >= 2}
    q_leaves = {t.split(".")[-1] for t in q_tokens if "." in t}
    all_q = q_tokens | q_leaves

    scored: List[Tuple[int, int, str]] = []
    for idx, ln in enumerate(lines):
        low = ln.lower()
        sc = 0
        if idx == 0:
            sc += 12  # Always prioritize function/method signature
        for tok in all_q:
            if tok in low:
                sc += 6 if len(tok) >= 5 else 3
        if re.search(r"\b(?:return|raise|assert|if|define|case)\b|0x[0-9a-fA-F]+", low):
            sc += 2
        if re.search(r"=", ln):
            sc += 1
        scored.append((sc, idx, " ".join(ln.split())))

    # Pick signature first, then highest-scoring lines, then re-sort by line index
    chosen_idxs: set[int] = {0}
    prefix = (deps_line + " ; ") if deps_line else ""
    cur_len = len(prefix) + len(scored[0][2])

    for _sc, idx, txt in sorted(scored[1:], key=lambda x: (-x[0], x[1])):
        add_len = len(txt) + 3
        if cur_len + add_len <= char_budget:
            chosen_idxs.add(idx)
            cur_len += add_len

    ordered_txt = " ; ".join(scored[i][2] for i in sorted(chosen_idxs))
    full = f"{prefix}{ordered_txt}"
    return full[:char_budget]


def pyknosis_pack_context(
    repo_root: Path,
    db_path: Path,
    query: str,
    *,
    query_vec: Optional[Sequence[float]] = None,
    total_char_budget: int = 1260,
    top_k: int = 3,
) -> Dict[str, Any]:
    """Build packed Evidence prompt under exact fixed budget (55%/25%/20% rank weights)."""
    candidates = retrieve_chunks(
        db_path,
        query,
        top_k=max(6, top_k * 2),
        query_vec=query_vec,
        mode="adaptive",
        window_chars=420,
    )
    kept, deduped_removed = pyknosis_deduplicate_chunks(candidates, top_k=top_k)
    weights = [0.55, 0.25, 0.20]
    raw_chars_total = 0
    packed_parts: List[str] = []
    deps_total = 0
    packed_chunks: List[Dict[str, Any]] = []

    for i, ch in enumerate(kept):
        w = weights[i] if i < len(weights) else (1.0 / float(max(1, len(kept))))
        budget_i = max(140, int(round(total_char_budget * w)))
        unit_text, unit_start = pyknosis_extract_complete_unit(repo_root, ch)
        raw_chars_total += len(unit_text)
        deps_line, n_deps = pyknosis_expand_dependencies(
            repo_root,
            ch,
            unit_text,
            max_dep_chars=max(80, int(budget_i * 0.25)),
        )
        deps_total += n_deps
        compressed = pyknosis_compress_unit(
            unit_text,
            query,
            char_budget=budget_i,
            deps_line=deps_line,
        )
        sanitized = _sanitize_untrusted_chunk(compressed)
        packed_parts.append(f"[{ch['rel_path']}:{unit_start} {ch['symbol']}] {sanitized}")
        pc = dict(ch)
        pc["snippet"] = compressed
        pc["pyknosis_start_line"] = unit_start
        packed_chunks.append(pc)

    evidence_block = "\n".join(packed_parts)
    prompt = f"Evidence:\n{evidence_block}\n\nQuestion: {query}\nAnswer concisely with exact values from Evidence:"
    return {
        "prompt": prompt,
        "chunks": packed_chunks,
        "raw_unit_chars": raw_chars_total,
        "packed_evidence_chars": sum(len(str(c["snippet"])) for c in packed_chunks),
        "char_budget": total_char_budget,
        "deduped_removed": deduped_removed,
        "deps_injected": deps_total,
    }


__all__ = [
    "HENOSIS_NEW_HOLDOUT_30Q",
    "verify_holdout_independence",
    "pyknosis_extract_complete_unit",
    "pyknosis_expand_dependencies",
    "pyknosis_deduplicate_chunks",
    "pyknosis_compress_unit",
    "pyknosis_pack_context",
]
