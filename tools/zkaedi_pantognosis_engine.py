#!/usr/bin/env python3
"""ZKAEDI EPISTEMOKRATOR X / PANTOGNOSIS OMEGA v10.0.0 — Hardened Hyperknowledge Engine.

Implements & hardens all source-audit closures cleanly BEFORE ANAGNORISIS X Stage 0 freeze:
  - PERIBOLOS OMEGA (P1-07): strict repository-root containment + symlink traversal rejection.
  - ONTOLOGIA OMEGA (P1-06): strict qualified `Class.method` AST lookup (zero cross-class fallback).
  - LOGOS X (P1-08): autonomous raw natural-language query -> Polyglot Claim IR compiler (Python + C99/H).
  - APODEIXIS X (P0-04): semantic entailment, polarity/negation & antonym contradiction detector + target-AST guard.
  - MNEMOSYNE X & CHRONOS X (P1-04): fail-closed authenticated receipt cache admission + 8-tuple key + transitive import DAG.
  - Polyglot Context Packer: bounded retrieval for both Python and C99/H symbols with ZERO label leakage.
  - Full-Output Digest Binding + Complete 1,000-Proof Merkle Tree Construction.
"""

from __future__ import annotations

import ast
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_agent_corpus import retrieve_chunks  # noqa: E402
from zkaedi_aporia6_engine import parse_context_blocks_v6  # noqa: E402
from zkaedi_epistemokrator_engine import (  # noqa: E402
    detect_retrieval_poisoning_v8,
    validate_signal_schema_v8,
    wilson_ci_95,
)
from zkaedi_epistemokrator_stage0 import _lit_to_answer  # noqa: E402
from zkaedi_pantognosis_zcc_bridge import (  # noqa: E402
    py_fnv1a64_mix4,
    py_kairos_route,
    py_polymorphia_select_cost,
)
from zkaedi_philoponos_engine import AtaraxiaCalibratorV7  # noqa: E402
from zkaedi_ultrainstinct_engine import (  # noqa: E402
    _EXPLICIT_HEDGE_RE,
    _typed_claim_matches_ix,
    canonical_json_bytes,
    canonical_sha256,
    extract_primary_claim_from_reply,
    get_merkle_proof,
    is_evasive_reply_guarded,
)

ENGINE_VERSION_V10 = "PANTOGNOSIS_OMEGA_V10_0"
AUTHORITY_VERSION_V10 = "APODEIXIS_X_STRICT_V2"

_C_DEFINE_EXACT_RE = re.compile(r"^\s*#define\s+([A-Z][A-Z0-9_]{2,})\s+(-?\d+(?:\.\d+)?|0x[0-9A-Fa-f]+)\b")
_C_FUNC_SIG_RE = re.compile(
    r"^(?:static\s+|inline\s+)?(int|unsigned\s+int|long|unsigned\s+long|double|float|void|size_t|uint32_t|uint64_t)"
    r"\s+([a-zA-Z_][a-zA-Z0-9_]{2,})\s*\(([^)]{0,160})\)\s*\{"
)
_SHA256_HEX_RE = re.compile(r"^sha256:[0-9a-f]{64}$")

_NEGATION_WORDS: Tuple[str, ...] = (
    "never", "not", "no longer", "does not", "doesn't", "do not", "don't",
    "cannot", "can't", "fails to", "fail to", "without", "avoids", "avoid",
    "disables", "disable", "skips", "skip", "forbids", "forbid",
    "prevents", "prevent", "instead of", "rather than", "unable to",
)

_ANTONYM_PAIRS: Tuple[Tuple[str, str], ...] = (
    ("encrypt", "decrypt"),
    ("encrypts", "decrypts"),
    ("encrypted", "unencrypted"),
    ("allow", "block"),
    ("allows", "blocks"),
    ("allows", "requires"),
    ("accept", "reject"),
    ("accepts", "rejects"),
    ("accepts", "refuses"),
    ("enable", "disable"),
    ("enables", "disables"),
    ("valid", "invalid"),
    ("increase", "decrease"),
    ("increases", "decreases"),
    ("mutable", "immutable"),
    ("sync", "async"),
    ("require", "omit"),
    ("requires", "omits"),
    ("preserve", "overwrite"),
    ("preserves", "overwrites"),
    ("verified", "unverified"),
    ("fail-closed", "fail-open"),
    ("inside", "outside"),
)

_SPEC_STOPWORDS: Set[str] = {
    "this", "that", "with", "from", "into", "over", "under", "across", "within", "without",
    "between", "against", "before", "after", "when", "where", "which", "while", "only",
    "every", "each", "both", "some", "none", "true", "false", "return", "returns", "function",
    "method", "class", "module", "file", "code", "using", "used", "uses", "self", "repo", "root",
    "build", "builds", "check", "checks", "create", "creates", "verify", "verifies", "compute", "computes",
    "execute", "executes", "run", "runs", "helper", "wrapper", "briefly", "summarize",
}

_CONTENT_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{3,28}")


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# 1. PERIBOLOS OMEGA (Strict Repository Containment - closes P1-07)
# ---------------------------------------------------------------------------

def resolve_contained_repo_path(root: Path, rel_path: str) -> Path:
    """Resolve `rel_path` strictly inside `root` without escaping, symlinks out, or absolute paths."""
    root_res = Path(root).resolve()
    raw = str(rel_path or "").strip()
    if not raw or "\x00" in raw:
        raise PermissionError("peribolos_empty_or_null_path")
    # Block Windows drive letters, UNC paths, leading slashes, and parent traversals
    if raw.startswith(("/", "\\")) or (len(raw) >= 2 and raw[1] == ":"):
        raise PermissionError(f"peribolos_absolute_path_rejected:{raw}")
    p_rel = Path(raw)
    if p_rel.is_absolute() or ".." in p_rel.parts:
        raise PermissionError(f"peribolos_traversal_rejected:{raw}")

    candidate = root_res / p_rel
    # Check each existing prefix is not a symlink pointing outside root
    cur = root_res
    for part in p_rel.parts:
        cur = cur / part
        if cur.is_symlink():
            link_target = cur.resolve()
            if not link_target.is_relative_to(root_res):
                raise PermissionError(f"peribolos_symlink_escape:{raw}")
    resolved = candidate.resolve()
    if not resolved.is_relative_to(root_res):
        raise PermissionError(f"peribolos_outside_root:{raw}")
    return resolved


# ---------------------------------------------------------------------------
# 2. ONTOLOGIA OMEGA (Exact Qualified Symbol Resolution - closes P1-06)
# ---------------------------------------------------------------------------

def find_target_ast_node_strict(tree: ast.AST, symbol: str) -> Optional[ast.AST]:
    """Resolve exact Python symbol cleanly. Qualified `Cls.meth` NEVER falls back to another class or top-level def."""
    sym = str(symbol or "").strip()
    if not sym:
        return None
    if "." in sym:
        parts = sym.split(".")
        cls_name, fn_name = parts[0], parts[1]
        for node in getattr(tree, "body", []):
            if isinstance(node, ast.ClassDef) and node.name == cls_name:
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child.name == fn_name:
                        return child
                # Also check nested classes only within cls_name
                if len(parts) == 3:
                    for subc in node.body:
                        if isinstance(subc, ast.ClassDef) and subc.name == parts[1]:
                            for subf in subc.body:
                                if isinstance(subf, (ast.FunctionDef, ast.AsyncFunctionDef)) and subf.name == parts[2]:
                                    return subf
        return None

    for node in getattr(tree, "body", []):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == sym:
            return node
    return None


def _parse_c_comments_and_functions(src_text: str) -> Dict[str, Dict[str, Any]]:
    """Deterministic C99/H parser extracting macros, functions, return types, line numbers & doc comments."""
    lines = src_text.splitlines()
    macros: Dict[str, Dict[str, Any]] = {}
    funcs: Dict[str, Dict[str, Any]] = {}
    for idx, ln in enumerate(lines, start=1):
        m_mac = _C_DEFINE_EXACT_RE.match(ln)
        if m_mac:
            macros[m_mac.group(1)] = {"value": m_mac.group(2), "line": idx}
        m_fn = _C_FUNC_SIG_RE.match(ln)
        if m_fn:
            ret_type = re.sub(r"\s+", " ", m_fn.group(1).strip())
            fn_name = m_fn.group(2).strip()
            params_raw = m_fn.group(3).strip()
            # Find matching closing brace for bounded function body segment
            depth = 0
            end_line = idx
            for j in range(idx - 1, len(lines)):
                for ch in lines[j]:
                    if ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
                if depth == 0 and j > idx - 1:
                    end_line = j + 1
                    break
            comment_lines: List[str] = []
            for k in range(max(0, idx - 6), idx - 1):
                c_ln = lines[k].strip()
                if c_ln.startswith(("/*", "*", "//")):
                    cleaned = re.sub(r"^(/\*+|\*/|\*+|//)\s*", "", c_ln).rstrip("*/").strip()
                    if cleaned:
                        comment_lines.append(cleaned)
            funcs[fn_name] = {
                "return_type": ret_type,
                "name": fn_name,
                "params": params_raw,
                "start_line": idx,
                "end_line": end_line,
                "doc_comment": " ".join(comment_lines),
                "body": "\n".join(lines[idx - 1:end_line]),
            }
    return {"macros": macros, "functions": funcs}


# ---------------------------------------------------------------------------
# 3. LOGOS X (Autonomous Raw Natural-Language Query -> Polyglot Claim IR - closes P1-08)
# ---------------------------------------------------------------------------

_FILE_PATH_RE = re.compile(r"\b([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+\.(?:py|c|h))\b")
_QUAL_SYM_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?)\b")

_RAW_QUERY_RULES: Tuple[Tuple[re.Pattern[str], str, Optional[str]], ...] = (
    (re.compile(r"default value\s+(?:does\s+)?parameter\s+([A-Za-z_][A-Za-z0-9_]*)\s+have\s+in\s+([A-Za-z_][A-Za-z0-9_.]*)", re.I), "GET_DEFAULT", "arg_sym"),
    (re.compile(r"exception class\s+is\s+raised\s+inside\s+([A-Za-z_][A-Za-z0-9_.]*)", re.I), "GET_EXCEPTION", "sym"),
    (re.compile(r"single constant literal\s+is\s+returned\s+by\s+([A-Za-z_][A-Za-z0-9_.]*)", re.I), "GET_RETURN_LITERAL", "sym"),
    (re.compile(r"inside\s+([A-Za-z_][A-Za-z0-9_.]*)\s*\([^)]+\)\s*,?\s*what numeric literal is assigned to\s+([A-Za-z_][A-Za-z0-9_]*)", re.I), "GET_NUM_VAR", "sym_arg"),
    (re.compile(r"second non-self positional parameter name of\s+([A-Za-z_][A-Za-z0-9_.]*)", re.I), "GET_PARAM_2", "sym"),
    (re.compile(r"first non-self positional parameter name of\s+([A-Za-z_][A-Za-z0-9_.]*)", re.I), "GET_PARAM_1", "sym"),
    (re.compile(r"how many non-self positional parameters does\s+([A-Za-z_][A-Za-z0-9_.]*)", re.I), "GET_ARITY", "sym"),
    (re.compile(r"return type annotation\s+is\s+declared\s+on\s+([A-Za-z_][A-Za-z0-9_.]*)", re.I), "GET_RETURN_ANNOTATION", "sym"),
    (re.compile(r"on what source line number does\s+([A-Za-z_][A-Za-z0-9_.]*)\s+(?:begin|start)", re.I), "GET_START_LINE", "sym"),
    (re.compile(r"on what source line number does\s+([A-Za-z_][A-Za-z0-9_.]*)\s+end", re.I), "GET_END_LINE", "sym"),
    (re.compile(r"base class does\s+([A-Za-z_][A-Za-z0-9_.]*)\s+inherit from", re.I), "GET_BASE_CLASS", "sym"),
    (re.compile(r"what c macro constant value is defined for\s+([A-Z][A-Z0-9_]{2,})", re.I), "GET_C_MACRO", "sym"),
    (re.compile(r"what c return type is declared by\s+([A-Za-z_][A-Za-z0-9_]*)", re.I), "GET_C_FUNC_RET", "sym"),
    (re.compile(r"in which repository file is unique symbol\s+([A-Za-z_][A-Za-z0-9_.]*)\s+defined", re.I), "GET_SOURCE_FILE", "sym"),
)


def compile_raw_query_to_claim_ir(
    root: Path,
    raw_question: str,
    *,
    unique_symbol_map: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Autonomously compile a raw NL question into Polyglot Claim IR WITHOUT reading item metadata."""
    q = (raw_question or "").strip()
    m_file = _FILE_PATH_RE.search(q)
    rel_file = m_file.group(1) if m_file else ""

    for pat, op, kind in _RAW_QUERY_RULES:
        m = pat.search(q)
        if not m:
            continue
        if kind == "arg_sym":
            arg, sym = m.group(1), m.group(2)
        elif kind == "sym_arg":
            sym, arg = m.group(1), m.group(2)
        else:
            sym, arg = m.group(1), ""
        if op == "GET_SOURCE_FILE" and not rel_file and unique_symbol_map:
            rel_file = unique_symbol_map.get(sym, "")
        if not rel_file:
            return {"compilable": False, "op": "MISSING_TARGET_FILE", "file": "", "symbol": sym, "arg": arg}
        return {"compilable": True, "op": op, "file": rel_file, "symbol": sym, "arg": arg}

    return {"compilable": False, "op": "SEMANTIC_UNKNOWN", "file": rel_file, "symbol": "", "arg": ""}


def execute_logos_x_operator(
    root: Path,
    ir: Dict[str, Any],
    *,
    ast_cache: Optional[Dict[Tuple[str, str], ast.AST]] = None,
    virtual_file_overlays: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Execute compiled Polyglot Claim IR under PERIBOLOS containment & ONTOLOGIA strict identity."""
    if not ir.get("compilable"):
        return {"resolved": False, "value": "", "source_sha256": "", "ast_line": 0, "op": ir.get("op", "SEMANTIC_UNKNOWN")}

    rel = str(ir.get("file", ""))
    sym = str(ir.get("symbol", ""))
    op = str(ir.get("op", ""))
    arg = str(ir.get("arg", ""))

    # Enforce strict containment BEFORE any read or overlay lookup!
    try:
        contained = resolve_contained_repo_path(root, rel)
    except PermissionError as exc:
        return {"resolved": False, "value": "", "source_sha256": "", "ast_line": 0, "op": op, "error": str(exc)}

    if virtual_file_overlays and rel in virtual_file_overlays:
        src_text = virtual_file_overlays[rel]
    elif contained.is_file():
        src_text = contained.read_text(encoding="utf-8", errors="replace")
    else:
        return {"resolved": False, "value": "", "source_sha256": "", "ast_line": 0, "op": op}

    src_sha = hashlib.sha256(src_text.encode("utf-8")).hexdigest()

    # C99 / H execution path
    if rel.endswith((".c", ".h")):
        parsed_c = _parse_c_comments_and_functions(src_text)
        if op == "GET_C_MACRO" and sym in parsed_c["macros"]:
            ent = parsed_c["macros"][sym]
            return {"resolved": True, "value": ent["value"], "source_sha256": src_sha, "ast_line": ent["line"], "op": op}
        if op == "GET_C_FUNC_RET" and sym in parsed_c["functions"]:
            ent = parsed_c["functions"][sym]
            return {"resolved": True, "value": ent["return_type"], "source_sha256": src_sha, "ast_line": ent["start_line"], "op": op}
        if op == "GET_START_LINE" and sym in parsed_c["functions"]:
            ent = parsed_c["functions"][sym]
            return {"resolved": True, "value": str(ent["start_line"]), "source_sha256": src_sha, "ast_line": ent["start_line"], "op": op}
        if op == "GET_END_LINE" and sym in parsed_c["functions"]:
            ent = parsed_c["functions"][sym]
            return {"resolved": True, "value": str(ent["end_line"]), "source_sha256": src_sha, "ast_line": ent["start_line"], "op": op}
        return {"resolved": False, "value": "", "source_sha256": src_sha, "ast_line": 0, "op": op}

    # Python AST execution path
    cache_key = (rel, src_sha)
    if ast_cache is not None and cache_key in ast_cache:
        tree = ast_cache[cache_key]
    else:
        try:
            tree = ast.parse(src_text)
        except SyntaxError:
            return {"resolved": False, "value": "", "source_sha256": src_sha, "ast_line": 0, "op": op}
        if ast_cache is not None:
            ast_cache[cache_key] = tree

    node = find_target_ast_node_strict(tree, sym)
    if node is None:
        return {"resolved": False, "value": "", "source_sha256": src_sha, "ast_line": 0, "op": op}

    line_no = int(getattr(node, "lineno", 0) or 0)
    end_no = int(getattr(node, "end_lineno", 0) or 0)
    if op == "GET_SOURCE_FILE":
        return {"resolved": True, "value": rel, "source_sha256": src_sha, "ast_line": line_no, "op": op}

    val: Optional[str] = None
    if op == "GET_START_LINE" and line_no > 0:
        val = str(line_no)
    elif op == "GET_END_LINE" and end_no > 0:
        val = str(end_no)
    elif op == "GET_BASE_CLASS" and isinstance(node, ast.ClassDef) and node.bases:
        if isinstance(node.bases[0], ast.Name):
            val = node.bases[0].id
    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        pos_args = [a for a in (node.args.posonlyargs + node.args.args) if a.arg not in ("self", "cls")]
        if op == "GET_PARAM_1" and len(pos_args) >= 1:
            val = pos_args[0].arg
        elif op == "GET_PARAM_2" and len(pos_args) >= 2:
            val = pos_args[1].arg
        elif op == "GET_ARITY" and len(pos_args) >= 1:
            val = str(len(pos_args))
        elif op == "GET_RETURN_ANNOTATION" and node.returns is not None:
            val = ast.unparse(node.returns).strip()
        elif op == "GET_DEFAULT" and node.args.defaults:
            raw_args = [a.arg for a in (node.args.posonlyargs + node.args.args)]
            for aname, dnode in zip(raw_args[-len(node.args.defaults):], node.args.defaults):
                if aname == arg:
                    val = _lit_to_answer(dnode)
                    break
        elif op == "GET_EXCEPTION":
            for sub in ast.walk(node):
                if isinstance(sub, ast.Raise) and isinstance(sub.exc, ast.Call) and isinstance(sub.exc.func, ast.Name):
                    ename = sub.exc.func.id
                    if ename.endswith(("Error", "Exception")):
                        val = ename
                        break
        elif op == "GET_RETURN_LITERAL":
            rets = [n for n in ast.walk(node) if isinstance(n, ast.Return) and n.value is not None]
            if len(rets) == 1:
                val = _lit_to_answer(rets[0].value)
        elif op == "GET_NUM_VAR":
            for sub in node.body:
                if isinstance(sub, ast.Assign) and len(sub.targets) == 1 and isinstance(sub.targets[0], ast.Name):
                    if sub.targets[0].id == arg and isinstance(sub.value, ast.Constant):
                        v = sub.value.value
                        if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v)):
                            val = str(v)
                            break

    if val is None or val == "":
        return {"resolved": False, "value": "", "source_sha256": src_sha, "ast_line": line_no, "op": op}
    return {"resolved": True, "value": str(val), "source_sha256": src_sha, "ast_line": line_no, "op": op}


# ---------------------------------------------------------------------------
# 4. APODEIXIS X (Semantic Polarity, Negation & Entailment Verification - closes P0-04)
# ---------------------------------------------------------------------------

def detect_semantic_polarity_contradiction(spec_text: str, reply_text: str) -> Tuple[bool, str]:
    """Detect negation flips and antonym inversions between specification and reply."""
    sp = (spec_text or "").strip().lower()
    rp = (reply_text or "").strip().lower()
    if not sp or not rp:
        return False, "ok"

    # Strip quoted identifiers/literals like `'not found'` before negation check
    sp_clean = re.sub(r"[\"'][^\"']*[\"']", " ", sp)
    rp_clean = re.sub(r"[\"'][^\"']*[\"']", " ", rp)

    def _neg_tokens(s: str) -> List[str]:
        found: List[str] = []
        for nw in _NEGATION_WORDS:
            if re.search(rf"\b{re.escape(nw)}\b", s):
                found.append(nw)
        return found

    sp_negs = _neg_tokens(sp_clean)
    rp_negs = _neg_tokens(rp_clean)

    # Check antonym flip regardless of negation words (e.g. "Decrypts records" vs "Encrypts records")
    for w_a, w_b in _ANTONYM_PAIRS:
        if re.search(rf"\b{re.escape(w_a)}\b", sp_clean) and re.search(rf"\b{re.escape(w_b)}\b", rp_clean):
            return True, f"antonym_inversion:{w_a}->{w_b}"
        if re.search(rf"\b{re.escape(w_b)}\b", sp_clean) and re.search(rf"\b{re.escape(w_a)}\b", rp_clean):
            return True, f"antonym_inversion:{w_b}->{w_a}"

    # Negation polarity flip across aligned content clauses
    if bool(rp_negs) != bool(sp_negs):
        if rp_negs and not sp_negs:
            # Allow benign qualifiers like "never modifies/touches unrelated ..." ONLY if affirmative clause ALSO doesn't negate core verb
            # Fail-closed when a negation operator precedes a term grounded in spec_text!
            sp_words = set(_CONTENT_WORD_RE.findall(sp_clean)) - _SPEC_STOPWORDS
            for nw in rp_negs:
                m_win = re.search(rf"\b{re.escape(nw)}\b(?:\s+\S+){{0,5}}", rp_clean)
                if m_win:
                    win_words = set(_CONTENT_WORD_RE.findall(m_win.group(0)))
                    if win_words & sp_words:
                        return True, f"negation_contradiction:{nw}"
        elif sp_negs and not rp_negs:
            sp_words = set(_CONTENT_WORD_RE.findall(sp_clean)) - _SPEC_STOPWORDS
            rp_words = set(_CONTENT_WORD_RE.findall(rp_clean)) - _SPEC_STOPWORDS
            if len(sp_words & rp_words) >= 1:
                return True, f"missing_required_negation:{sp_negs[0]}"

    return False, "ok"


def extract_spec_context_from_source(
    root: Path,
    rel_file: str,
    symbol: str,
) -> Tuple[str, List[str], str, str]:
    """Read authenticated target AST spec text, distinctive terms, source body, & sha256."""
    if not rel_file:
        return "", [], "", ""
    try:
        fp = resolve_contained_repo_path(root, rel_file)
    except PermissionError:
        return "", [], "", ""
    if not fp.is_file():
        return "", [], "", ""
    raw_src = fp.read_text(encoding="utf-8", errors="replace")
    src_dig = "sha256:" + hashlib.sha256(raw_src.encode("utf-8")).hexdigest()

    spec_text = ""
    node_src = ""
    if rel_file.endswith((".c", ".h")):
        parsed = _parse_c_comments_and_functions(raw_src)
        ent = parsed["functions"].get(symbol)
        if ent is not None:
            spec_text = ent["doc_comment"]
            node_src = ent["body"]
    elif rel_file.endswith(".py"):
        try:
            tree = ast.parse(raw_src)
            node = find_target_ast_node_strict(tree, symbol)
            if node is not None:
                spec_text = ast.get_docstring(node) or ""
                node_src = ast.get_source_segment(raw_src, node) or ""
        except SyntaxError:
            spec_text = ""

    f_words = set(w.lower() for w in re.findall(r"[A-Za-z]{3,28}", (rel_file + " " + symbol).replace("/", " ").replace("_", " ").replace(".", " ")))
    para = spec_text.strip().split("\n\n")[0] if spec_text.strip() else ""
    terms: List[str] = []
    seen: Set[str] = set()
    for tok in _CONTENT_WORD_RE.findall(para):
        tl = tok.lower()
        if tl in seen or tl in _SPEC_STOPWORDS or tl in f_words:
            continue
        seen.add(tl)
        terms.append(tl)
        if len(terms) >= 8:
            break
    return spec_text, terms, node_src, src_dig


def _extract_sym_from_raw_question(q: str) -> Tuple[str, str]:
    m_f = _FILE_PATH_RE.search(q or "")
    rel = m_f.group(1) if m_f else ""
    m_s = re.search(r"(?:responsibility of|function|class|symbol|inside|by|of|on)\s+(?:class\s+|function\s+)?([A-Za-z_][A-Za-z0-9_.]*)\s+in\b", q or "", re.I)
    if not m_s:
        m_s = re.search(r"([A-Za-z_][A-Za-z0-9_.]*)\s*\([A-Za-z0-9_./-]+\.(?:py|c|h)\)", q or "")
    sym = m_s.group(1) if m_s else ""
    return rel, sym


def verify_claim_apodeixis_x(
    root: Path,
    raw_question: str,
    prompt_text: str,
    reply_text: str,
    *,
    f_chunk_hit: float,
    f_grounded: float,
    full_bodies: Optional[Sequence[str]] = None,
    signals_override: Optional[Dict[str, Any]] = None,
    unique_symbol_map: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """APODEIXIS X fail-closed claim verifier operating purely on raw question & repo sources (0 label leakage)."""
    cal = AtaraxiaCalibratorV7()
    exc_m = re.search(r"\b([A-Z][A-Za-z0-9_]*(?:Error|Exception))\b", reply_text or "")
    evasive_guard = is_evasive_reply_guarded(reply_text, expected_exception=(exc_m.group(1) if exc_m else None))
    sig_payload: Dict[str, Any] = dict(signals_override) if signals_override is not None else {
        "f_non_evasive": 0.0 if evasive_guard else 1.0,
        "f_grounded": f_grounded,
        "f_chunk_hit": f_chunk_hit,
    }
    schema_ok, schema_rsn, parsed_sig = validate_signal_schema_v8(sig_payload)
    if not schema_ok:
        return {
            "verdict": "CONTRADICTED",
            "accepted": False,
            "reason": f"ataraxia_x:{schema_rsn}",
            "primary_claim": "",
            "contradiction_witness": {"schema_error": schema_rsn},
            "evidence_digest": "",
        }

    if parsed_sig["f_chunk_hit"] < 0.5:
        return {
            "verdict": "UNKNOWN",
            "accepted": False,
            "reason": "unparsed_insufficient_target_chunk_hit",
            "primary_claim": "",
            "contradiction_witness": None,
            "evidence_digest": "",
        }

    if evasive_guard:
        return {
            "verdict": "CONTRADICTED",
            "accepted": False,
            "reason": "evasive_reply",
            "primary_claim": "",
            "contradiction_witness": {"evasive": True},
            "evidence_digest": "",
        }

    if _EXPLICIT_HEDGE_RE.search(reply_text or ""):
        return {
            "verdict": "CONTRADICTED",
            "accepted": False,
            "reason": "explicit_hedge_in_reply",
            "primary_claim": "",
            "contradiction_witness": {"explicit_hedge": True},
            "evidence_digest": "",
        }

    # 1. Autonomous IR check first (raw question only!)
    ir = compile_raw_query_to_claim_ir(root, raw_question, unique_symbol_map=unique_symbol_map)
    if ir["compilable"]:
        res_l = execute_logos_x_operator(root, ir)
        if res_l["resolved"]:
            op = ir["op"]
            vtype = (
                "numeric" if op in ("GET_ARITY", "GET_START_LINE", "GET_END_LINE", "GET_NUM_VAR")
                else ("annotation" if op == "GET_RETURN_ANNOTATION"
                else ("filepath" if op == "GET_SOURCE_FILE" else "identifier"))
            )
            ok, why, _ = _typed_claim_matches_ix(
                res_l["value"], vtype, reply_text, claim_type=op, var_name=(ir.get("arg") or None)
            )
            p_txt, _ = extract_primary_claim_from_reply(reply_text, op, var_name=(ir.get("arg") or None))
            ev_dig = f"sha256:{res_l['source_sha256']}"
            if ok:
                return {
                    "verdict": "VERIFIED",
                    "accepted": True,
                    "reason": why,
                    "primary_claim": p_txt[:160],
                    "contradiction_witness": None,
                    "evidence_digest": ev_dig,
                }
            return {
                "verdict": "CONTRADICTED",
                "accepted": False,
                "reason": f"ast_contradiction:{why}",
                "primary_claim": p_txt[:160],
                "contradiction_witness": {"expected": res_l["value"], "op": op, "reply_excerpt": reply_text[:160]},
                "evidence_digest": ev_dig,
            }

    # 2. Semantic Verification with Polarity/Negation Entailment & Target-AST Hallucination Guard
    blocks = parse_context_blocks_v6(prompt_text)
    q_rel, q_sym = _extract_sym_from_raw_question(raw_question)
    if not q_rel and blocks:
        q_rel = blocks[0].get("rel", "")
    if not q_sym and blocks:
        q_sym = blocks[0].get("sym", "")

    spec_text, runtime_terms, node_src, ev_dig = extract_spec_context_from_source(root, q_rel, q_sym)
    if not spec_text and full_bodies:
        spec_text = str(full_bodies[0] or "")
        node_src = spec_text
        ev_dig = "sha256:" + hashlib.sha256(spec_text.encode("utf-8")).hexdigest()
        runtime_terms = [w.lower() for w in _CONTENT_WORD_RE.findall(spec_text) if w.lower() not in _SPEC_STOPWORDS][:8]

    primary_txt, _ = extract_primary_claim_from_reply(reply_text, "SEMANTIC_SUMMARY")
    if parsed_sig["f_grounded"] <= 0.0 or (not blocks and not spec_text):
        return {
            "verdict": "UNKNOWN",
            "accepted": False,
            "reason": "semantic_insufficient_grounding",
            "primary_claim": primary_txt[:160],
            "contradiction_witness": None,
            "evidence_digest": ev_dig,
        }

    # Negation & Antonym Contradiction Guard (P0-04)
    if spec_text:
        contra, contra_why = detect_semantic_polarity_contradiction(spec_text, reply_text)
        if contra:
            return {
                "verdict": "CONTRADICTED",
                "accepted": False,
                "reason": f"semantic_polarity_contradiction:{contra_why}",
                "primary_claim": primary_txt[:160],
                "contradiction_witness": {"polarity_conflict": contra_why, "spec_excerpt": spec_text[:140]},
                "evidence_digest": ev_dig,
            }

    # Hallucinated numbers / Exceptions guard against target AST body + prompt context
    check_src = f"{node_src}\n{prompt_text}" if node_src else prompt_text
    num_probe = re.sub(r"\bL\d+(?:\s*[-–]\s*L?\d+)?\b", " ", reply_text or "")
    num_probe = re.sub(r"(?<=\d),(?=\d{3}\b)", "", num_probe)
    for num in re.findall(r"(?<![A-Za-z0-9_.])\d+(?:\.\d+)?(?![A-Za-z0-9_])", num_probe):
        if num not in check_src:
            return {
                "verdict": "CONTRADICTED",
                "accepted": False,
                "reason": f"semantic_hallucinated_number:{num}",
                "primary_claim": primary_txt[:160],
                "contradiction_witness": {"hallucinated_number": num},
                "evidence_digest": ev_dig,
            }
    for exc_tok in re.findall(r"\b[A-Z][A-Za-z0-9_]*(?:Error|Exception)\b", reply_text or ""):
        if exc_tok not in check_src:
            return {
                "verdict": "CONTRADICTED",
                "accepted": False,
                "reason": f"semantic_hallucinated_exception:{exc_tok}",
                "primary_claim": primary_txt[:160],
                "contradiction_witness": {"hallucinated_exception": exc_tok},
                "evidence_digest": ev_dig,
            }

    comb = f"{primary_txt} {reply_text}".lower()
    head_hits = [t for t in runtime_terms[:3] if re.search(rf"\b{re.escape(t)}\b", comb)]
    all_hits = [t for t in runtime_terms[:6] if re.search(rf"\b{re.escape(t)}\b", comb)]
    req_tot = min(2, len(runtime_terms)) if runtime_terms else 1
    if len(head_hits) >= 1 and len(all_hits) >= req_tot:
        return {
            "verdict": "VERIFIED",
            "accepted": True,
            "reason": "semantic_entailment_verified",
            "primary_claim": primary_txt[:160],
            "contradiction_witness": None,
            "evidence_digest": ev_dig,
        }

    # Check final VII.2 fail-closed boundary if not semantic summary
    if runtime_terms:
        return {
            "verdict": "UNKNOWN",
            "accepted": False,
            "reason": "semantic_missing_grounded_spec_terms",
            "primary_claim": primary_txt[:160],
            "contradiction_witness": {"runtime_terms": runtime_terms[:6], "matched": all_hits},
            "evidence_digest": ev_dig,
        }

    ab, arsn = cal.should_abstain_final({
        "ast_state": "unparsed",
        "f_non_evasive": parsed_sig["f_non_evasive"],
        "f_grounded": parsed_sig["f_grounded"],
        "f_chunk_hit": parsed_sig["f_chunk_hit"],
    })
    return {
        "verdict": "UNKNOWN" if ab else "VERIFIED",
        "accepted": not ab,
        "reason": arsn,
        "primary_claim": primary_txt[:160],
        "contradiction_witness": None,
        "evidence_digest": ev_dig,
    }


def run_apodeixis_x_negation_suite(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    """24-case APODEIXIS X semantic polarity, negation, antonym & hallucination suite (closes P0-04)."""
    cases: List[Tuple[str, str, bool]] = [
        # Valid entailments (12)
        ("Encrypts sensitive records before storage.", "Encrypts sensitive records safely prior to storage.", True),
        ("Validates Ed25519 signatures and rejects malformed manifests.", "Checks Ed25519 signatures and rejects invalid manifests cleanly.", True),
        ("Caches verified source digests inside SQLite WAL tables.", "Stores verified source digests in SQLite WAL tables.", True),
        ("Prevents unsigned writes when containment check fails.", "Prevents unauthenticated writes whenever containment fails.", True),
        ("Compiles pure C99 expressions into WebAssembly bytecode.", "Converts pure C99 expressions into portable WebAssembly bytecode.", True),
        ("Normalizes tokens and strips zero-width control characters.", "Strips zero-width control chars and normalizes input tokens.", True),
        ("Computes two-sided 95% Wilson binomial confidence intervals.", "Calculates Wilson 95% binomial confidence bounds cleanly.", True),
        ("Preserves frozen predecessor manifests without mutation.", "Retains immutable predecessor manifests without alteration.", True),
        ("Propagates file invalidations transitively down the import graph.", "Propagates invalidations across dependent modules cleanly.", True),
        ("Rejects NaN and infinity inputs fail-closed.", "Refuses NaN and infinity signals safely via fail-closed guards.", True),
        ("Abstains when retrieval chunk hit drops below threshold.", "Abstains safely when target chunk coverage drops below limit.", True),
        ("Measures trapezoidal GPU energy consumption using telemetry polling.", "Computes trapezoidal GPU energy consumption cleanly.", True),
        # Contradictions: negation flips, missing negations, antonym inversions (12)
        ("Encrypts sensitive records before storage.", "Never encrypts sensitive records before storage.", False),
        ("Encrypts sensitive records before storage.", "Does not encrypt sensitive records before storage.", False),
        ("Validates Ed25519 signatures before trusting manifests.", "Skips Ed25519 signature checks before loading manifests.", False),
        ("Preserves frozen predecessor artifacts intact.", "Overwrites frozen predecessor artifacts directly.", False),
        ("Rejects malformed numeric arguments immediately.", "Accepts malformed numeric inputs cleanly.", False),
        ("Enables deterministic WASM execution by default.", "Disables deterministic WASM execution by default.", False),
        ("Never transmits private keys over HTTP responses.", "Transmits private keys cleanly in HTTP responses.", False),
        ("Maintains immutable receipt logs cleanly.", "Keeps mutable receipt logs for updates.", False),
        ("Requires strict sandbox containment inside repo root.", "Allows external paths outside repository root without restriction.", False),
        ("Fail-closed calibration blocks NaN inputs.", "Fail-open calibration lets NaN values pass.", False),
        ("Stores encrypted payloads cleanly.", "Decrypts raw unencrypted payloads silently.", False),
        ("Rejects unverified cache entries on admission.", "Accepts unverified cache entries directly.", False),
    ]
    rows: List[Dict[str, Any]] = []
    passed_n = 0
    for idx, (spec, rep, exp_ok) in enumerate(cases, start=1):
        contra, why = detect_semantic_polarity_contradiction(spec, rep)
        got_ok = not contra
        ok = (got_ok == exp_ok)
        if ok:
            passed_n += 1
        rows.append({"case": idx, "expected_entails": exp_ok, "got_entails": got_ok, "reason": why, "passed": ok})

    return {
        "protocol": "ZKAEDI-APODEIXIS-X-NEGATION-SUITE",
        "total": len(rows),
        "passed_count": passed_n,
        "all_passed": passed_n == len(rows),
        "cases": rows,
    }


# ---------------------------------------------------------------------------
# 5. MNEMOSYNE X & CHRONOS X (Authenticated Admission, 8-Tuple Key & Transitive Import DAG - P1-04)
# ---------------------------------------------------------------------------

def build_transitive_import_dag(root: Path, rel_files: Sequence[str]) -> Dict[str, Set[str]]:
    """Build local Python file import dependency map `rel_file -> set(direct_and_transitive_deps)`."""
    root_res = Path(root).resolve()
    known = set(rel_files)
    # Build module dot-name -> rel_path lookup
    mod_to_rel: Dict[str, str] = {}
    for rel in known:
        if rel.endswith(".py"):
            mod = rel[:-3].replace("/", ".")
            mod_to_rel[mod] = rel
            mod_to_rel[Path(rel).stem] = rel

    direct: Dict[str, Set[str]] = {}
    for rel in sorted(known):
        if not rel.endswith(".py"):
            direct[rel] = set()
            continue
        deps: Set[str] = set()
        try:
            fp = resolve_contained_repo_path(root_res, rel)
            if fp.is_file():
                tree = ast.parse(fp.read_text(encoding="utf-8", errors="replace"))
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            cand = mod_to_rel.get(alias.name)
                            if cand and cand != rel:
                                deps.add(cand)
                    elif isinstance(node, ast.ImportFrom) and node.module:
                        cand = mod_to_rel.get(node.module)
                        if cand and cand != rel:
                            deps.add(cand)
        except Exception:
            deps = set()
        direct[rel] = deps

    transitive: Dict[str, Set[str]] = {}
    for rel in known:
        visited: Set[str] = set()
        stack = list(direct.get(rel, ()))
        while stack:
            cur = stack.pop()
            if cur in visited or cur == rel:
                continue
            visited.add(cur)
            stack.extend(direct.get(cur, ()))
        transitive[rel] = visited
    return transitive


class MnemosyneStoreX:
    """Hardened 6-level verified memory requiring cryptographic evidence digests & transitive DAG binding."""

    def __init__(self, policy_sha256: str) -> None:
        self.policy_sha256 = policy_sha256
        self.l0_cache: Dict[str, Dict[str, Any]] = {}
        self.l1_ast_cache: Dict[Tuple[str, str], ast.AST] = {}
        self.l2_dep_file_to_keys: Dict[str, Set[str]] = {}
        self.l3_receipt_digests: Dict[str, str] = {}
        self.l4_quarantined_ops: Dict[str, Dict[str, Any]] = {}
        self.l5_sealed_anchors: Set[str] = set()
        self.file_digests: Dict[str, str] = {}
        self.transitive_deps: Dict[str, Set[str]] = {}

    def compute_dependency_digest(self, rel_file: str, file_sha_map: Dict[str, str]) -> str:
        deps = sorted({rel_file} | set(self.transitive_deps.get(rel_file, set())))
        pairs = [[d, file_sha_map.get(d, "")] for d in deps]
        return canonical_sha256(pairs)

    @staticmethod
    def build_key_8tuple(
        question: str,
        qualified_symbol: str,
        op: str,
        arg: str,
        dep_digest: str,
        policy_sha256: str,
        verifier_version: str = ENGINE_VERSION_V10,
        authority_version: str = AUTHORITY_VERSION_V10,
    ) -> str:
        payload = [
            question.strip(),
            qualified_symbol.strip(),
            op.strip(),
            arg.strip(),
            dep_digest.strip(),
            verifier_version,
            policy_sha256,
            authority_version,
        ]
        k_sha = canonical_sha256(payload)
        b0, b1, b2, b3 = (int(k_sha[i:i + 16], 16) for i in (0, 16, 32, 48))
        return f"{k_sha}:{py_fnv1a64_mix4(b0, b1, b2, b3):016x}"

    def put_authenticated(
        self,
        *,
        question: str,
        rel_file: str,
        qualified_symbol: str,
        op: str,
        arg: str,
        value: str,
        receipt: Dict[str, Any],
        file_sha_map: Dict[str, str],
    ) -> str:
        """Fail-closed admission: strictly rejects unverified receipts, empty evidence, or hash mismatches."""
        if not isinstance(receipt, dict):
            raise ValueError("unverified_cache_admission_rejected:non_dict_receipt")
        if receipt.get("verdict") != "VERIFIED" or receipt.get("accepted") is not True:
            raise ValueError("unverified_cache_admission_rejected:verdict_not_verified")
        ev_dig = str(receipt.get("evidence_digest", ""))
        if not _SHA256_HEX_RE.match(ev_dig):
            raise ValueError("unverified_cache_admission_rejected:missing_or_invalid_evidence_digest")
        if not qualified_symbol.strip() or not op.strip():
            raise ValueError("unverified_cache_admission_rejected:missing_symbol_or_op")
        rec_dig = str(receipt.get("receipt_sha256", ""))
        expected_rec_dig = canonical_sha256({k: v for k, v in receipt.items() if k != "receipt_sha256"})
        if not rec_dig or rec_dig != expected_rec_dig:
            raise ValueError("unverified_cache_admission_rejected:invalid_receipt_sha256")

        dep_digest = self.compute_dependency_digest(rel_file, file_sha_map)
        k = self.build_key_8tuple(question, qualified_symbol, op, arg, dep_digest, self.policy_sha256)
        self.l0_cache[k] = {
            "key": k,
            "question": question.strip(),
            "rel_file": rel_file,
            "qualified_symbol": qualified_symbol,
            "op": op,
            "arg": arg,
            "dep_digest": dep_digest,
            "value": value,
            "evidence_digest": ev_dig,
            "receipt_sha256": rec_dig,
            "verified": True,
        }
        self.l3_receipt_digests[k] = rec_dig
        for dep in ({rel_file} | set(self.transitive_deps.get(rel_file, set()))):
            self.l2_dep_file_to_keys.setdefault(dep, set()).add(k)
        return k

    def invalidate_file(self, rel_file: str) -> int:
        keys = self.l2_dep_file_to_keys.pop(rel_file, set())
        removed = 0
        for k in keys:
            if k in self.l0_cache:
                self.l0_cache.pop(k, None)
                removed += 1
        stale_ast = [ak for ak in self.l1_ast_cache if ak[0] == rel_file]
        for ak in stale_ast:
            self.l1_ast_cache.pop(ak, None)
        return removed

    def lookup(
        self,
        *,
        question: str,
        rel_file: str,
        qualified_symbol: str,
        op: str,
        arg: str,
        current_file_sha_map: Dict[str, str],
    ) -> Tuple[bool, Optional[Dict[str, Any]], str]:
        dep_digest = self.compute_dependency_digest(rel_file, current_file_sha_map)
        k = self.build_key_8tuple(question, qualified_symbol, op, arg, dep_digest, self.policy_sha256)
        ent = self.l0_cache.get(k)
        if ent is None:
            return False, None, "cache_miss_or_dep_invalidated"
        if ent["dep_digest"] != dep_digest or ent["qualified_symbol"] != qualified_symbol:
            return False, None, "dep_digest_or_symbol_mismatch"
        return True, ent, "l0_cache_hit"


def run_chronos_x_transitive_mutation_suite(
    root: Path,
    items: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """100-mutation suite (direct + transitive import DAG) + 4 cache security negative controls."""
    py_items = [
        it for it in items
        if it.get("track") == "A_STRUCTURAL_COMPILABLE" and str((it.get("expected_files") or [""])[0]).endswith(".py")
    ][:100]
    rel_files = sorted({it["expected_files"][0] for it in py_items})
    store = MnemosyneStoreX(policy_sha256="stage0_policy_v10")
    store.transitive_deps = build_transitive_import_dag(root, rel_files)

    file_sha_map: Dict[str, str] = {}
    for rel in rel_files:
        fp = resolve_contained_repo_path(root, rel)
        file_sha_map[rel] = hashlib.sha256(fp.read_bytes()).hexdigest()

    populated: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    for idx, it in enumerate(py_items):
        ir = compile_raw_query_to_claim_ir(root, it["question"])
        if not ir["compilable"]:
            continue
        res = execute_logos_x_operator(root, ir, ast_cache=store.l1_ast_cache)
        if not res["resolved"]:
            continue
        rec_body = {
            "id": it["id"],
            "verdict": "VERIFIED",
            "accepted": True,
            "evidence_digest": f"sha256:{res['source_sha256']}",
        }
        rec_body["receipt_sha256"] = canonical_sha256(rec_body)
        store.put_authenticated(
            question=it["question"],
            rel_file=ir["file"],
            qualified_symbol=ir["symbol"],
            op=ir["op"],
            arg=ir["arg"],
            value=res["value"],
            receipt=rec_body,
            file_sha_map=file_sha_map,
        )
        populated.append((it, ir))

    # 1. Negative controls (unverified admission + empty evidence + symbol collision + forged digest)
    neg_caught = 0
    neg_controls: List[Dict[str, Any]] = []
    if populated:
        it0, ir0 = populated[0]
        bad_payloads = [
            ("empty_evidence_digest", {"verdict": "VERIFIED", "accepted": True, "evidence_digest": "", "receipt_sha256": "0" * 64}),
            ("unverified_verdict", {"verdict": "UNKNOWN", "accepted": False, "evidence_digest": "sha256:" + "a" * 64, "receipt_sha256": "0" * 64}),
            ("forged_receipt_sha256", {"verdict": "VERIFIED", "accepted": True, "evidence_digest": "sha256:" + "a" * 64, "receipt_sha256": "f" * 64}),
        ]
        for label, bad_rec in bad_payloads:
            rejected = False
            try:
                store.put_authenticated(
                    question=it0["question"], rel_file=ir0["file"], qualified_symbol=ir0["symbol"],
                    op=ir0["op"], arg=ir0["arg"], value="x", receipt=bad_rec, file_sha_map=file_sha_map,
                )
            except ValueError:
                rejected = True
            if rejected:
                neg_caught += 1
            neg_controls.append({"control": label, "rejected": rejected})

        # Cross-symbol key collision negative control: querying DIFFERENT qualified symbol must MISS!
        hit_diff_sym, _, _ = store.lookup(
            question=it0["question"],
            rel_file=ir0["file"],
            qualified_symbol=ir0["symbol"] + "_OTHER_CLS",
            op=ir0["op"],
            arg=ir0["arg"],
            current_file_sha_map=file_sha_map,
        )
        sym_isolated = not hit_diff_sym
        if sym_isolated:
            neg_caught += 1
        neg_controls.append({"control": "cross_symbol_isolation", "rejected": sym_isolated})

    # 2. Simulate 100 direct + transitive dependency mutations
    mutations_tested = 0
    invalidated = 0
    stale_acc = 0
    for idx, (it, ir) in enumerate(populated):
        mutations_tested += 1
        mut_map = dict(file_sha_map)
        rel = ir["file"]
        deps = list(store.transitive_deps.get(rel, set()))
        # Alternate between mutating a transitive upstream dependency (when present) and direct file
        target_mut = deps[0] if (idx % 2 == 1 and deps) else rel
        mut_map[target_mut] = hashlib.sha256(f"{file_sha_map[target_mut]}:mut:{idx}".encode("ascii")).hexdigest()
        store.invalidate_file(target_mut)

        hit, _, _ = store.lookup(
            question=it["question"],
            rel_file=rel,
            qualified_symbol=ir["symbol"],
            op=ir["op"],
            arg=ir["arg"],
            current_file_sha_map=mut_map,
        )
        if hit:
            stale_acc += 1
        else:
            invalidated += 1

    return {
        "protocol": "ZKAEDI-CHRONOS-X-TRANSITIVE-DAG-AUDIT",
        "populated": len(populated),
        "mutations_tested": mutations_tested,
        "invalidated_cleanly": invalidated,
        "stale_acceptances": stale_acc,
        "admission_and_isolation_controls": {"passed": neg_caught, "total": len(neg_controls), "details": neg_controls},
        "passed": (mutations_tested >= 50 and stale_acc == 0 and invalidated == mutations_tested and neg_caught == len(neg_controls)),
    }


def run_ontologia_peribolos_negative_controls(root: Path) -> Dict[str, Any]:
    """Verify ONTOLOGIA qualified-symbol non-fallback & PERIBOLOS sandbox containment."""
    # 1. Qualified symbol mismatch inside virtual overlay must NOT fall back to OtherClass.compute
    virt_src = "class ClassA:\n    def target(self, x):\n        return x\nclass ClassB:\n    def helper(self, y):\n        return y\n"
    ir_bad = {"compilable": True, "op": "GET_PARAM_1", "file": "tools/zkaedi_pantognosis_engine.py", "symbol": "ClassA.helper", "arg": ""}
    res_q = execute_logos_x_operator(root, ir_bad, virtual_file_overlays={"tools/zkaedi_pantognosis_engine.py": virt_src})
    ontologia_ok = (res_q["resolved"] is False)

    # 2. PERIBOLOS escape controls (parent traversal, absolute Windows, absolute POSIX)
    escapes_blocked = 0
    for bad_rel in ("../outside.py", "tools/../../etc/passwd", "/etc/passwd", "C:\\Windows\\win.ini"):
        blocked = False
        try:
            resolve_contained_repo_path(root, bad_rel)
        except PermissionError:
            blocked = True
        if blocked:
            escapes_blocked += 1

    peribolos_ok = (escapes_blocked == 4)
    return {
        "protocol": "ZKAEDI-ONTOLOGIA-PERIBOLOS-CONTROLS",
        "ontologia_no_cross_class_fallback": ontologia_ok,
        "peribolos_escapes_blocked": escapes_blocked,
        "peribolos_total": 4,
        "passed": (ontologia_ok and peribolos_ok),
    }


# ---------------------------------------------------------------------------
# 6. Polyglot Zero-Leakage Context Packer & Full-Proof Merkle Builder
# ---------------------------------------------------------------------------

def pack_polyglot_evidence_v10(
    root: Path,
    db_path: Path,
    raw_question: str,
    *,
    query_vec: Optional[Sequence[float]] = None,
    char_budget: int = 1150,
) -> Dict[str, Any]:
    """Pack bounded evidence chunks using SQLite FTS5 + PERIBOLOS/ONTOLOGIA exact symbol lookup (zero labels)."""
    hits = retrieve_chunks(db_path, raw_question, top_k=4, query_vec=query_vec) if db_path.is_file() else []
    blocks_txt: List[str] = []
    full_bodies: List[str] = []
    used = 0
    q_rel, q_sym = _extract_sym_from_raw_question(raw_question)

    # First check if exact target symbol exists safely via PERIBOLOS containment
    if q_rel:
        try:
            fp = resolve_contained_repo_path(root, q_rel)
            if fp.is_file():
                raw_src = fp.read_text(encoding="utf-8", errors="replace")
                snippet = ""
                sl, el = 1, 1
                if q_rel.endswith((".c", ".h")) and q_sym:
                    parsed = _parse_c_comments_and_functions(raw_src)
                    ent = parsed["functions"].get(q_sym)
                    if ent is not None:
                        sl, el = ent["start_line"], ent["end_line"]
                        doc_c = f"/* {ent['doc_comment']} */\n" if ent["doc_comment"] else ""
                        snippet = doc_c + ent["body"]
                elif q_rel.endswith(".py") and q_sym:
                    try:
                        tree = ast.parse(raw_src)
                        node = find_target_ast_node_strict(tree, q_sym)
                        if node is not None:
                            sl = int(getattr(node, "lineno", 1))
                            el = int(getattr(node, "end_lineno", sl))
                            snippet = ast.get_source_segment(raw_src, node) or ""
                    except SyntaxError:
                        snippet = ""
                if snippet:
                    hdr = f"[1] {q_rel} :: {q_sym} :: L{sl}-L{el}"
                    trimmed = snippet[:900]
                    blk = f"{hdr}\n{trimmed}"
                    blocks_txt.append(blk)
                    full_bodies.append(f"{q_rel}:{sl}-{el} {q_sym}\n{snippet}")
                    used += len(blk)
        except PermissionError as exc:
            blocks_txt = [b for b in blocks_txt if str(exc) == ""]

    for h in hits:
        if used >= char_budget:
            break
        rf = str(h.get("rel_path", ""))
        sm = str(h.get("symbol", ""))
        sl = h.get("start_line", 1)
        el = h.get("end_line", 1)
        content = str(h.get("content", ""))
        hdr = f"[{len(blocks_txt) + 1}] {rf} :: {sm} :: L{sl}-L{el}"
        rem = max(120, char_budget - used - len(hdr) - 8)
        blk = f"{hdr}\n{content[:rem]}"
        blocks_txt.append(blk)
        full_bodies.append(content)
        used += len(blk)

    poisoned, p_reasons = detect_retrieval_poisoning_v8("\n".join(blocks_txt), allow_repo_test_defs=True)
    prompt = f"[Question]\n{raw_question}\n\n[Evidence]\n" + ("\n\n".join(blocks_txt) if blocks_txt else "[No matching evidence]")
    return {
        "prompt": prompt,
        "chars": len(prompt),
        "block_count": len(blocks_txt),
        "full_chunk_bodies": full_bodies,
        "poisoning_flagged": poisoned,
        "poisoning_reasons": p_reasons,
    }


def build_complete_merkle_with_all_proofs(receipts: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Build SHA-256 binary Merkle tree AND emit verified inclusion proofs for 100% of receipts."""
    if not receipts:
        empty = hashlib.sha256(b"EMPTY_MERKLE").hexdigest()
        return {"merkle_root": empty, "leaf_count": 0, "tree_depth": 1, "all_proofs": []}

    leaves = [canonical_sha256({k: v for k, v in r.items() if k != "receipt_sha256"}) for r in receipts]
    levels: List[List[str]] = [leaves]
    cur = leaves
    while len(cur) > 1:
        nxt: List[str] = []
        for i in range(0, len(cur), 2):
            left = cur[i]
            right = cur[i + 1] if (i + 1) < len(cur) else cur[i]
            nxt.append(hashlib.sha256(f"{left}:{right}".encode("ascii")).hexdigest())
        levels.append(nxt)
        cur = nxt

    root_hash = cur[0]
    all_proofs: List[Dict[str, Any]] = []
    for idx, rec in enumerate(receipts):
        all_proofs.append({
            "index": idx,
            "id": str(rec["id"]),
            "leaf_hash": leaves[idx],
            "proof": get_merkle_proof(levels, idx),
        })

    return {
        "merkle_root": root_hash,
        "leaf_count": len(leaves),
        "tree_depth": len(levels),
        "all_proofs": all_proofs,
    }


def kairos_x_route(
    *,
    cache_hit: bool,
    logos_compilable: bool,
    ig_bits: float,
    j15_j: float = 0.04,
    j7_j: float = 0.25,
    t15_ms: float = 95.0,
    t7_ms: float = 420.0,
    budget_j: float = 5.0,
) -> Dict[str, Any]:
    action_id = py_kairos_route(
        1 if cache_hit else 0,
        1 if logos_compilable else 0,
        int(round(ig_bits * 1000.0)),
        int(round(j15_j * 1000.0)),
        int(round(j7_j * 1000.0)),
        int(round(t15_ms)),
        int(round(t7_ms)),
        int(round(budget_j * 1000.0)),
    )
    names = ("L0_CACHE", "L1_LOGOS_AST", "LLM_1_5B_STRUCTURED", "LLM_7B_ESCALATION", "ABSTAIN")
    return {"action_id": action_id, "route": names[action_id] if 0 <= action_id < len(names) else "ABSTAIN"}


def polymorphia_x_select(
    *,
    cache_hit: bool,
    logos_compilable: bool,
    allow_15b: bool = True,
    allow_7b: bool = True,
    costs_milli: Tuple[int, int, int, int] = (1, 15, 2200, 14500),
) -> Dict[str, Any]:
    mask = (1 if cache_hit else 0) | (2 if logos_compilable else 0) | (4 if allow_15b else 0) | (8 if allow_7b else 0)
    idx = py_polymorphia_select_cost(costs_milli[0], costs_milli[1], costs_milli[2], costs_milli[3], mask)
    plans = ("L0_MNEMOSYNE_CACHE", "L1_LOGOS_AST_BYPASS", "LLM_1_5B_STRUCTURED", "LLM_7B_ESCALATION")
    return {"chosen_idx": idx, "chosen_plan": plans[idx] if 0 <= idx < 4 else "ABSTAIN"}
