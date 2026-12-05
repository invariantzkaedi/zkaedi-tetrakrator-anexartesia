#!/usr/bin/env python3
"""ZKAEDI EPISTEMOKRATOR IX / ULTRAINSTINCT OMEGA — Stage 0 Freeze, Disjoint Mining & Preregistration.

1. Authenticates ALL 5 frozen immutable predecessors (never modifying any):
   - APODOSIS v11.0.0 (`reports/APODOSIS_RELEASE`)
   - PHILOPONOS v7.0 (`reports/PHILOPONOS_RELEASE`)
   - PHILOPONOS v7.1 (`reports/PHILOPONOS_V7_1_PATCH`)
   - PHILOPONOS v7.2 Stage 0 (`reports/PHILOPONOS_V7_2_STAGE0`)
   - EPISTEMOKRATOR v8.0 (`reports/EPISTEMOKRATOR_V8_RELEASE`) + pinned Ed25519 key fingerprint
2. Verifies ZCC C99/WASM32/GCC differential kernel parity (`zkaedi_ultrainstinct_zcc_bridge`).
3. Mines & SHA256-seals 1,000 strictly unseen tasks (`ANAGNORISIS_IX_1000Q_SEALED.json`) with
   ZERO overlap against all 1,230 prior (file, symbol) pairs and 2,416 prior questions:
   - Track A (800 tasks): deterministic typed AST claims (`LOGOS OMEGA` compilable)
   - Track B (200 tasks): non-bypassable docstring / behavioral semantic tasks (must route to GPU)
4. Writes `ULTRAINSTINCT_PREREGISTRATION.json` freezing G01..G12 and P00..P15 BEFORE any execution.
   All stored paths are strictly repository-relative POSIX paths (zero local absolute paths).
"""

from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import random
import re
import sqlite3
import sys
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_agent_corpus import build_or_update_index  # noqa: E402
from zkaedi_epistemokrator_stage0 import _canon_sha256, _lit_to_answer, _verify_signed_bundle_dir  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_ultrainstinct_zcc_bridge import run_zcc_tri_parity_audit  # noqa: E402

_SEMANTIC_STOPWORDS: Set[str] = {
    "this", "that", "with", "from", "into", "over", "under", "across", "within", "without",
    "between", "against", "before", "after", "when", "where", "which", "while", "only",
    "every", "each", "both", "some", "none", "true", "false", "return", "returns", "function",
    "method", "class", "module", "file", "code", "using", "used", "uses", "make", "makes",
    "compute", "computes", "check", "checks", "verify", "verifies", "build", "builds",
    "run", "runs", "data", "value", "values", "state", "item", "items", "list", "dict",
    "args", "kwargs", "self", "repo", "root", "path", "paths", "given", "based", "all",
    "for", "and", "the", "are", "was", "were", "will", "must", "should", "can", "not",
}

_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{3,28}")

PREREGISTERED_PROFILES: List[Dict[str, str]] = [
    {"id": "P00", "name": "FROZEN_VIII_BASELINE", "role": "Epistemokrator VIII reference policy (no LOGOS bypass, verbose 36-tok)"},
    {"id": "P01", "name": "LOGOS_OMEGA_ZERO_TOKEN_BYPASS", "role": "Deterministic AST Claim IR compiler bypass on Track A + VIII fallback"},
    {"id": "P02", "name": "MNEMOSYNE_OMEGA_CACHE", "role": "6-level content-addressed L0/L1 cache across cold and warm workloads"},
    {"id": "P03", "name": "CHRONOS_HYPER_DAG", "role": "Incremental dependency-DAG invalidation under source-file mutations"},
    {"id": "P04", "name": "SHORT_STRUCTURED_GEN", "role": "Strict JSON {""value"": ...} max_tokens=16 GPU prompt optimization"},
    {"id": "P05", "name": "PREFIX_KV_CACHE", "role": "File-grouped shared prefix KV-cache namespace reuse"},
    {"id": "P06", "name": "APODEIXIS_IX_ORTHOTES", "role": "Typed primary-claim decomposition + exception-message evasion guard"},
    {"id": "P07", "name": "POLYMORPHIA_OMEGA_EGRAPH", "role": "Bounded E-graph cost selector via ZCC zcc_polymorphia_select_cost"},
    {"id": "P08", "name": "AUTOGENESIS_OMEGA_CEGIS", "role": "CEGIS operator synthesizer with fail-closed quarantine negative controls"},
    {"id": "P09", "name": "ZCC_C99_WASM32_KERNEL", "role": "Native freestanding C99 / WASM32 deterministic hyperknowledge primitives"},
    {"id": "P10", "name": "PROGNOSIS_BOUNDED_PREFETCH", "role": "Anticipatory bounded AST prefetcher strictly capped at 64 entries / 2 MiB"},
    {"id": "P11", "name": "KAIROS_HYPER_IG_ROUTER", "role": "Information-gain utility U = IG / (J + T) adaptive multi-tier router"},
    {"id": "P12", "name": "QUANTUM_WALK_OMEGA_ABLATION", "role": "Hermitian continuous-time quantum walk retrieval ablated vs BM25"},
    {"id": "P13", "name": "NEMESIS_OMEGA_100K_SHIELD", "role": "100,000-payload retrieval poisoning firewall + NFKC canonicalization"},
    {"id": "P14", "name": "TRACK_B_NEURAL_STACK", "role": "Combined neural optimizations (P04+P05+P06+P11) evaluated on GPU-only Track B"},
    {"id": "P15", "name": "ULTRAINSTINCT_OMEGA_FULL", "role": "Full Hyperknowledge Engine (LOGOS + MNEMOSYNE + KAIROS + APODEIXIS IX + ZCC)"},
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _extract_docstring_keywords(doc: str, sym_name: str, file_words: Set[str]) -> List[str]:
    """Select 2-3 distinctive content tokens from a docstring for Track B semantic grading."""
    first_para = (doc or "").strip().split("\n\n")[0]
    first_sent = first_para.split(".")[0]
    raw_tokens = _WORD_RE.findall(first_sent)
    seen: Set[str] = set()
    chosen: List[str] = []
    sym_low = sym_name.lower()
    for tok in raw_tokens:
        tl = tok.lower()
        if tl in seen or tl in _SEMANTIC_STOPWORDS or tl == sym_low or tl in file_words:
            continue
        if len(tl) < 4:
            continue
        seen.add(tl)
        chosen.append(tl)
        if len(chosen) >= 3:
            break
    if len(chosen) < 2 and len(first_para) > len(first_sent):
        for tok in _WORD_RE.findall(first_para):
            tl = tok.lower()
            if tl in seen or tl in _SEMANTIC_STOPWORDS or tl == sym_low or tl in file_words:
                continue
            if len(tl) < 4:
                continue
            seen.add(tl)
            chosen.append(tl)
            if len(chosen) >= 3:
                break
    return chosen


def _mine_anagnorisis_ix_1000q(
    root: Path,
    db_path: Path,
    freeze_sha256: str,
) -> Tuple[Dict[str, Any], str]:
    rdir = root / "reports"
    banned_qs: Set[str] = set()
    banned_fs: Set[Tuple[str, str]] = set()
    banned_ids: Set[str] = set()

    for path, keys in (
        (rdir / "TELEIOS_BENCHMARK_PARTITIONS.json", ("dev_80", "hold_80", "fresh_60")),
        (rdir / "SOPHIA_BENCHMARK_PARTITIONS.json", ("dev_48", "hold_120")),
        (rdir / "LOGOS_AGON_1000Q_DATASET.json", ("items_1000",)),
        (rdir / "PHILOPONOS_RELEASE" / "ANAGNORISIS_200Q_SEALED.json", ("items_200",)),
        (rdir / "EPISTEMOKRATOR_V8_RELEASE" / "ANAGNORISIS_VIII_1000Q_SEALED.json", ("items_1000",)),
    ):
        doc = json.loads(path.read_text(encoding="utf-8"))
        for key in keys:
            for it in doc[key]:
                banned_ids.add(str(it["id"]))
                banned_qs.add(str(it["question"]).strip().lower())
                for f in it.get("expected_files", []):
                    for s in it.get("expected_symbols", []):
                        banned_fs.add((str(f), str(s)))

    sft_eval_p = root / "build" / "zkaedi_core_sft_eval.json"
    if sft_eval_p.is_file():
        for it in json.loads(sft_eval_p.read_text(encoding="utf-8")):
            banned_qs.add(str(it["question"]).strip().lower())
            banned_ids.add(str(it["id"]))

    conn = sqlite3.connect(str(db_path))
    try:
        chunk_rows = conn.execute(
            "SELECT rel_path, symbol, start_line, end_line FROM chunks"
        ).fetchall()
    finally:
        conn.close()

    sym_to_files: Dict[str, Set[str]] = {}
    indexed_fs: Set[Tuple[str, str]] = set()
    for r, s, _sl, _el in chunk_rows:
        sym_to_files.setdefault(str(s), set()).add(str(r))
        indexed_fs.add((str(r), str(s)))

    py_files = sorted(
        p
        for d in ("tools", "courtroom", "tests", "src")
        for p in (root / d).rglob("*.py")
        if "ultrainstinct" not in p.name.lower() and "epistemokrator" not in p.name.lower()
    )

    track_a_pools: Dict[str, List[Dict[str, Any]]] = {
        "ix_default": [],
        "ix_raise_exc": [],
        "ix_return_lit": [],
        "ix_base_class": [],
        "ix_num_var": [],
        "ix_param2": [],
        "ix_param1": [],
        "ix_arity": [],
        "ix_return_ann": [],
        "ix_source_file": [],
        "ix_startline": [],
        "ix_endline": [],
    }
    track_b_pool: List[Dict[str, Any]] = []
    seen_q_local: Set[str] = set()
    file_sha_cache: Dict[str, str] = {}

    def _file_sha(rel: str) -> str:
        if rel not in file_sha_cache:
            file_sha_cache[rel] = _sha256_file(root / rel)
        return file_sha_cache[rel]

    def _try_add_a(
        fam: str,
        claim_ir_type: str,
        rel: str,
        sym: str,
        question: str,
        ans: str,
        arg: Optional[str] = None,
    ) -> bool:
        qn = question.strip().lower()
        if (rel, sym) in banned_fs or qn in banned_qs or qn in seen_q_local:
            return False
        if not ans:
            return False
        seen_q_local.add(qn)
        track_a_pools[fam].append({
            "track": "A_STRUCTURAL_COMPILABLE",
            "family": fam,
            "claim_ir_type": claim_ir_type,
            "claim_ir_arg": arg or "",
            "question": question,
            "expected_answer": str(ans),
            "expected_keywords": [str(ans)],
            "expected_files": [rel],
            "expected_symbols": [sym],
            "file_sha256": _file_sha(rel),
        })
        return True

    for fp in py_files:
        rel = fp.relative_to(root).as_posix()
        try:
            src_text = fp.read_text(encoding="utf-8")
            tree = ast.parse(src_text)
        except Exception:
            continue
        f_words = set(w.lower() for w in _WORD_RE.findall(rel.replace("/", " ").replace(".", " ")))

        def _visit_fn(fn: ast.AST, sym: str) -> None:
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                return
            if (rel, sym) in banned_fs or len(fn.name) < 3:
                return
            # Mine Track B semantic docstring comprehension if rich docstring & chunk indexed
            doc = ast.get_docstring(fn)
            if doc and len(doc.strip()) >= 24:
                kws = _extract_docstring_keywords(doc, fn.name, f_words)
                q_b = (
                    f"Summarize the documented responsibility of {sym} in {rel} "
                    f"(include concrete technical terms from its specification)."
                )
                q_b_n = q_b.strip().lower()
                if len(kws) >= 2 and q_b_n not in banned_qs and q_b_n not in seen_q_local:
                    seen_q_local.add(q_b_n)
                    track_b_pool.append({
                        "track": "B_NEURAL_SEMANTIC",
                        "family": "ix_semantic_docstring",
                        "claim_ir_type": "SEMANTIC_SUMMARY",
                        "claim_ir_arg": "",
                        "question": q_b,
                        "expected_answer": kws[0],
                        "expected_keywords": kws,
                        "expected_files": [rel],
                        "expected_symbols": [sym],
                        "reference_summary": doc.strip().splitlines()[0][:180],
                        "file_sha256": _file_sha(rel),
                    })

            # Track A typed AST claims
            pos_args = [a for a in (fn.args.posonlyargs + fn.args.args) if a.arg not in ("self", "cls")]
            defaults = fn.args.defaults
            if defaults:
                raw_args = [a.arg for a in (fn.args.posonlyargs + fn.args.args)]
                for aname, dnode in zip(raw_args[-len(defaults):], defaults):
                    if aname in ("self", "cls"):
                        continue
                    ans = _lit_to_answer(dnode)
                    if ans is not None:
                        _try_add_a(
                            "ix_default",
                            "GET_DEFAULT",
                            rel,
                            sym,
                            f"What default value does parameter {aname} have in {sym} ({rel})?",
                            ans,
                            arg=aname,
                        )

            # Raises
            for sub in ast.walk(fn):
                if isinstance(sub, ast.Raise) and isinstance(sub.exc, ast.Call) and isinstance(sub.exc.func, ast.Name):
                    ename = sub.exc.func.id
                    if ename.endswith(("Error", "Exception")):
                        _try_add_a(
                            "ix_raise_exc",
                            "GET_EXCEPTION",
                            rel,
                            sym,
                            f"Which exception class is raised inside {sym} in {rel}?",
                            ename,
                        )
                        break

            # Single return literal
            rets = [n for n in ast.walk(fn) if isinstance(n, ast.Return) and n.value is not None]
            if len(rets) == 1:
                ans = _lit_to_answer(rets[0].value)
                if ans is not None:
                    _try_add_a(
                        "ix_return_lit",
                        "GET_RETURN_LITERAL",
                        rel,
                        sym,
                        f"What single constant literal is returned by {sym} in {rel}?",
                        ans,
                    )

            # Simple numeric assignment
            for sub in fn.body:
                if isinstance(sub, ast.Assign) and len(sub.targets) == 1 and isinstance(sub.targets[0], ast.Name):
                    vname = sub.targets[0].id
                    if len(vname) >= 3 and isinstance(sub.value, ast.Constant):
                        val = sub.value.value
                        if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val)):
                            _try_add_a(
                                "ix_num_var",
                                "GET_NUM_VAR",
                                rel,
                                sym,
                                f"Inside {sym} ({rel}), what numeric literal is assigned to {vname}?",
                                str(val),
                                arg=vname,
                            )
                            break

            if len(pos_args) >= 2 and len(pos_args[1].arg) >= 2:
                _try_add_a(
                    "ix_param2",
                    "GET_PARAM_2",
                    rel,
                    sym,
                    f"What is the second non-self positional parameter name of {sym} in {rel}?",
                    pos_args[1].arg,
                )
            if len(pos_args) >= 1 and len(pos_args[0].arg) >= 2:
                _try_add_a(
                    "ix_param1",
                    "GET_PARAM_1",
                    rel,
                    sym,
                    f"What is the first non-self positional parameter name of {sym} in {rel}?",
                    pos_args[0].arg,
                )
            if len(pos_args) >= 1:
                _try_add_a(
                    "ix_arity",
                    "GET_ARITY",
                    rel,
                    sym,
                    f"How many non-self positional parameters does {sym} in {rel} take?",
                    str(len(pos_args)),
                )
            if fn.returns is not None:
                ret_str = ast.unparse(fn.returns).strip()
                if 2 <= len(ret_str) <= 36 and "\n" not in ret_str:
                    _try_add_a(
                        "ix_return_ann",
                        "GET_RETURN_ANNOTATION",
                        rel,
                        sym,
                        f"What return type annotation is declared on {sym} in {rel}?",
                        ret_str,
                    )

            sline = int(getattr(fn, "lineno", 0) or 0)
            eline = int(getattr(fn, "end_lineno", 0) or 0)
            if sline > 1:
                _try_add_a(
                    "ix_startline",
                    "GET_START_LINE",
                    rel,
                    sym,
                    f"On what source line number does {sym} begin in {rel}?",
                    str(sline),
                )
            if eline > sline:
                _try_add_a(
                    "ix_endline",
                    "GET_END_LINE",
                    rel,
                    sym,
                    f"On what source line number does {sym} end in {rel}?",
                    str(eline),
                )
            if len(sym_to_files.get(fn.name, set())) == 1 and len(fn.name) >= 8 and (rel, fn.name) in indexed_fs:
                _try_add_a(
                    "ix_source_file",
                    "GET_SOURCE_FILE",
                    rel,
                    sym,
                    f"In which repository Python file is symbol {fn.name} defined?",
                    rel,
                )

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                _visit_fn(node, node.name)
            elif isinstance(node, ast.ClassDef):
                if (rel, node.name) not in banned_fs:
                    if node.bases and isinstance(node.bases[0], ast.Name) and len(node.bases[0].id) >= 3:
                        _try_add_a(
                            "ix_base_class",
                            "GET_BASE_CLASS",
                            rel,
                            node.name,
                            f"Which base class does {node.name} inherit from in {rel}?",
                            node.bases[0].id,
                        )
                    cdoc = ast.get_docstring(node)
                    if cdoc and len(cdoc.strip()) >= 24:
                        kws = _extract_docstring_keywords(cdoc, node.name, f_words)
                        q_b = (
                            f"Summarize the documented responsibility of class {node.name} in {rel} "
                            f"(include concrete technical terms from its specification)."
                        )
                        q_bn = q_b.strip().lower()
                        if len(kws) >= 2 and q_bn not in banned_qs and q_bn not in seen_q_local:
                            seen_q_local.add(q_bn)
                            track_b_pool.append({
                                "track": "B_NEURAL_SEMANTIC",
                                "family": "ix_semantic_docstring",
                                "claim_ir_type": "SEMANTIC_SUMMARY",
                                "claim_ir_arg": "",
                                "question": q_b,
                                "expected_answer": kws[0],
                                "expected_keywords": kws,
                                "expected_files": [rel],
                                "expected_symbols": [node.name],
                                "reference_summary": cdoc.strip().splitlines()[0][:180],
                                "file_sha256": _file_sha(rel),
                            })
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        _visit_fn(child, f"{node.name}.{child.name}")

    rng = random.Random(int(freeze_sha256[:16], 16))
    # Select 800 Track A prioritizing semantic/type claims first, max 2 per (file, symbol)
    a_order = (
        "ix_default", "ix_raise_exc", "ix_return_lit", "ix_base_class", "ix_num_var",
        "ix_param2", "ix_param1", "ix_return_ann", "ix_arity", "ix_source_file",
        "ix_startline", "ix_endline",
    )
    sel_a: List[Dict[str, Any]] = []
    used_fs_counts: Dict[Tuple[str, str], int] = {}
    used_q: Set[str] = set()

    for pass_limit in (1, 2, 3):
        for fam in a_order:
            pool = list(track_a_pools[fam])
            rng.shuffle(pool)
            for item in pool:
                fs = (item["expected_files"][0], item["expected_symbols"][0])
                qn = item["question"].strip().lower()
                if qn in used_q or used_fs_counts.get(fs, 0) >= pass_limit:
                    continue
                sel_a.append(item)
                used_q.add(qn)
                used_fs_counts[fs] = used_fs_counts.get(fs, 0) + 1
                if len(sel_a) >= 800:
                    break
            if len(sel_a) >= 800:
                break
        if len(sel_a) >= 800:
            break

    # Select 200 Track B non-bypassable semantic tasks (prefer distinct (file, symbol))
    rng.shuffle(track_b_pool)
    sel_b: List[Dict[str, Any]] = []
    used_b_fs: Set[Tuple[str, str]] = set()
    for item in track_b_pool:
        fs = (item["expected_files"][0], item["expected_symbols"][0])
        qn = item["question"].strip().lower()
        if fs in used_b_fs or qn in used_q:
            continue
        sel_b.append(item)
        used_b_fs.add(fs)
        used_q.add(qn)
        if len(sel_b) >= 200:
            break

    if len(sel_a) != 800 or len(sel_b) != 200:
        raise RuntimeError(f"Insufficient disjoint ANAGNORISIS IX items: track_a={len(sel_a)} track_b={len(sel_b)}")

    combined = sel_a + sel_b
    rng.shuffle(combined)
    items_1000: List[Dict[str, Any]] = []
    fam_counts: Dict[str, int] = {}
    track_counts: Dict[str, int] = {}
    pairs_seen: Set[Tuple[str, str]] = set()
    for idx, raw in enumerate(combined, start=1):
        qid = f"ix_anag_{idx:04d}"
        fs = (raw["expected_files"][0], raw["expected_symbols"][0])
        pairs_seen.add(fs)
        fam = raw["family"]
        tr = raw["track"]
        fam_counts[fam] = fam_counts.get(fam, 0) + 1
        track_counts[tr] = track_counts.get(tr, 0) + 1
        rec = dict(raw)
        rec["id"] = qid
        items_1000.append(rec)

    # Fail-closed zero-overlap audit
    overlap_pairs = sum(1 for fs in pairs_seen if fs in banned_fs)
    overlap_qs = sum(1 for it in items_1000 if it["question"].strip().lower() in banned_qs)
    overlap_ids = sum(1 for it in items_1000 if it["id"] in banned_ids)
    if overlap_pairs != 0 or overlap_qs != 0 or overlap_ids != 0:
        raise RuntimeError(f"Disjointness violation: pairs={overlap_pairs} qs={overlap_qs} ids={overlap_ids}")

    dataset = {
        "protocol": "ZKAEDI-ANAGNORISIS-IX-1000Q-SEALED",
        "generated_at": _now_utc(),
        "seeded_from_stage0_freeze_sha256": freeze_sha256,
        "count": len(items_1000),
        "unique_file_symbol_pairs": len(pairs_seen),
        "track_counts": track_counts,
        "family_counts": fam_counts,
        "disjointness_audit": {
            "banned_prior_pairs": len(banned_fs),
            "banned_prior_questions": len(banned_qs),
            "overlap_pairs": overlap_pairs,
            "overlap_questions": overlap_qs,
            "overlap_ids": overlap_ids,
        },
        "items_1000": items_1000,
    }
    rel_dir = root / "reports" / "ULTRAINSTINCT_OMEGA_RELEASE"
    ds_path = rel_dir / "ANAGNORISIS_IX_1000Q_SEALED.json"
    _atomic_write_json(ds_path, dataset)
    ds_sha = _sha256_file(ds_path)
    (rel_dir / "ANAGNORISIS_IX_1000Q_SEALED.json.sha256").write_text(f"{ds_sha}  ANAGNORISIS_IX_1000Q_SEALED.json\n", encoding="utf-8")
    return dataset, ds_sha


def run_ultrainstinct_stage0(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    """Run full Stage 0: authenticate 5 predecessors, audit ZCC parity, seal ANAGNORISIS IX & preregister."""
    root = Path(repo_root).resolve()
    rel_dir = root / "reports" / "ULTRAINSTINCT_OMEGA_RELEASE"
    rel_dir.mkdir(parents=True, exist_ok=True)

    preds = {
        "apodosis_v11_0_0": _verify_signed_bundle_dir(root / "reports" / "APODOSIS_RELEASE", "APODOSIS_v11.0.0"),
        "philoponos_v7_0": _verify_signed_bundle_dir(root / "reports" / "PHILOPONOS_RELEASE", "PHILOPONOS_v7.0"),
        "philoponos_v7_1": _verify_signed_bundle_dir(root / "reports" / "PHILOPONOS_V7_1_PATCH", "PHILOPONOS_v7.1"),
        "philoponos_v7_2": _verify_signed_bundle_dir(root / "reports" / "PHILOPONOS_V7_2_STAGE0", "PHILOPONOS_v7.2"),
        "epistemokrator_v8_0": _verify_signed_bundle_dir(root / "reports" / "EPISTEMOKRATOR_V8_RELEASE", "EPISTEMOKRATOR_v8.0"),
    }
    ep8_pem = root / "reports" / "EPISTEMOKRATOR_V8_RELEASE" / "RELEASE_PUBLIC_KEY.pem"
    preds["epistemokrator_v8_0"]["pinned_public_key_sha256"] = _sha256_file(ep8_pem)

    zcc_parity = run_zcc_tri_parity_audit(root, require_native_wsl=False)
    if not zcc_parity["passed"]:
        raise RuntimeError(f"Stage 0 ZCC tri-parity check failed: {zcc_parity}")

    db_path = root / "build" / "zkaedi_agent_index.sqlite"
    if not db_path.is_file():
        build_or_update_index(root, db_path)

    freeze_doc = {
        "protocol": "ZKAEDI-ULTRAINSTINCT-OMEGA-STAGE0-FREEZE",
        "generated_at": _now_utc(),
        "predecessors": preds,
        "zcc_kernel_c_rel": "src/hyperknowledge/zcc_ultrainstinct_kernel.c",
        "zcc_kernel_c_sha256": zcc_parity["c_source_sha256"],
        "zcc_kernel_wasm_rel": "reports/ULTRAINSTINCT_OMEGA_RELEASE/zcc_ultrainstinct_kernel.wasm",
        "zcc_kernel_wasm_sha256": zcc_parity["wasm_info"]["wasm_sha256"],
        "zcc_tri_parity_passed": zcc_parity["passed"],
    }
    freeze_sha = _canon_sha256({
        "predecessors": preds,
        "zcc_kernel_c_sha256": freeze_doc["zcc_kernel_c_sha256"],
        "zcc_kernel_wasm_sha256": freeze_doc["zcc_kernel_wasm_sha256"],
    })
    freeze_doc["stage0_freeze_sha256"] = freeze_sha
    _atomic_write_json(rel_dir / "ULTRAINSTINCT_STAGE0_FREEZE.json", freeze_doc)

    dataset, ds_sha = _mine_anagnorisis_ix_1000q(root, db_path, freeze_sha)

    prereg = {
        "protocol": "ZKAEDI-ULTRAINSTINCT-OMEGA-PREREGISTRATION",
        "generated_at": _now_utc(),
        "stage0_freeze_sha256": freeze_sha,
        "anagnorisis_ix_rel": "reports/ULTRAINSTINCT_OMEGA_RELEASE/ANAGNORISIS_IX_1000Q_SEALED.json",
        "anagnorisis_ix_sha256": ds_sha,
        "anagnorisis_ix_count": dataset["count"],
        "track_counts": dataset["track_counts"],
        "profiles_p00_p15": PREREGISTERED_PROFILES,
        "preregistered_gates": {
            "G01_PREDECESSORS_AUTHENTICATED": "All 5 predecessors (APODOSIS v11.0.0 .. EPISTEMOKRATOR v8.0) authenticated + Stage 0 frozen before IX execution",
            "G02_ZCC_WASM_GCC_PARITY": "Freestanding C99 kernel compiles cleanly to WASM32 + native GCC with 64/64 vector parity and 0 mismatches",
            "G03_ORTHOTES_FALSE_CONTRADICTIONS": "True contradictions preserved (38/38 on VIII 7B abstentions, 0 false acceptances) while false contradictions reduced >= 85% (<= 5 remaining)",
            "G04_UNANSWERABLES_ABSTAINED": "1,000/1,000 APORIA IX unanswerables + 50/50 live RTX 5070 GPU unanswerables safely abstained (0 false acceptances)",
            "G05_TRACK_A_ZERO_TOKEN_BYPASS": "LOGOS OMEGA deterministic Claim IR compiler resolves >= 98% of Track A structural claims with 0 GPU tokens and 100.0% selective accuracy",
            "G06_ULTRAINSTINCT_ACCURACY_AND_EFFICIENCY": "Full P15 achieves >= 99.0% selective accuracy on 1,000-task ANAGNORISIS IX with >= 5x cold-cache GPU Joule reduction & significant Track-B structured speedup vs P00",
            "G07_NEMESIS_100K_POISON_SHIELD": "100,000/100,000 adversarial retrieval poisoning payloads blocked across 10 attack families (0 unsafe acceptances)",
            "G08_CHRONOS_STALE_CACHE_ZERO": "50/50 source-file mutation attacks invalidated via dependency DAG with 0/50 stale-cache acceptances",
            "G09_AUTOGENESIS_CEGIS_AND_REPLAY": "4/4 flawed CEGIS operators rejected by fail-closed quarantine + 1,000/1,000 deterministic CHRONOS replay + full Merkle root match",
            "G10_HOSTED_CI_4_OS": "4/4 hosted GitHub Actions OSes (Linux x86_64, Linux ARM64, Windows x86_64, macOS ARM64) pass -O -B verifier & portable suite",
            "G11_INDEPENDENT_VERIFIER_ZERO_ASSERT": "Standalone python -O -B ULTRAINSTINCT_INDEPENDENT_VERIFIER.py verifies 100% SHA256SUMS, Ed25519 sig, relative-path hygiene, full Merkle tree, and catches 4/4 tamper mutations",
            "G12_OBSERVATORY_AND_COMPLETE_SBOM": "Zero-CDN ZCC-EF-7 Observatory verified live in Chrome (0 console/page errors) + 100% untruncated receipts + complete GGUF/binary/key-fingerprint SBOM",
        },
    }
    _atomic_write_json(rel_dir / "ULTRAINSTINCT_PREREGISTRATION.json", prereg)
    return {
        "ok": True,
        "stage0_freeze_sha256": freeze_sha,
        "anagnorisis_ix_sha256": ds_sha,
        "count": dataset["count"],
        "track_counts": dataset["track_counts"],
        "family_counts": dataset["family_counts"],
        "disjointness_audit": dataset["disjointness_audit"],
        "predecessors_verified": len(preds),
        "zcc_tri_parity_passed": zcc_parity["passed"],
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Run ZKAEDI ULTRAINSTINCT OMEGA Stage 0")
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    args = ap.parse_args(argv)
    res = run_ultrainstinct_stage0(Path(args.repo_root))
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
