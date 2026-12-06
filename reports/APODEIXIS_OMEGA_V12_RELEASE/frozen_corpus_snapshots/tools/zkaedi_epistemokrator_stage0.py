#!/usr/bin/env python3
"""ZKAEDI EPISTEMOKRATOR VIII — Stage 0: Immutable PHILOPONOS VII.2 Seal & ANAGNORISIS VIII 1000Q.

1. Authenticates frozen predecessors:
   - APODOSIS v11.0.0 (`reports/APODOSIS_RELEASE/SHA256SUMS`)
   - PHILOPONOS v7.0 (`reports/PHILOPONOS_RELEASE/SHA256SUMS`)
   - PHILOPONOS v7.1 (`reports/PHILOPONOS_V7_1_PATCH/SHA256SUMS`)
2. Verifies 100% fail-closed boundary matrix on hardened AtaraxiaCalibratorV7.should_abstain_final
   (`0.4999`, `0.5`, `0.5001`, `NaN`, `+inf`, `-inf`, `None`, `"nan"`, `True`, `-0.01`, `1.01`, `{}`).
3. Cryptographically seals Stage 0 PHILOPONOS VII.2 inside `reports/PHILOPONOS_V7_2_STAGE0/`
   with Ed25519 signature (`SHA256SUMS.sig`).
4. Deterministically mines & pre-seals 1,000 genuinely unseen tasks (`ANAGNORISIS_VIII_1000Q_SEALED.json`)
   strictly disjoint from all 573 prior (file, symbol) pairs and all 1,368 prior questions.
5. Writes `EPISTEMOKRATOR_V8_PREREGISTRATION.json` freezing G01..G12 before any VIII execution.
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
import textwrap
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_agent_corpus import build_or_update_index  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_logos_ed25519 import sign_ed25519, verify_ed25519  # noqa: E402
from zkaedi_philoponos_engine import AtaraxiaCalibratorV7  # noqa: E402
from zkaedi_tetrakrator_receipts import load_or_create_release_keypair  # noqa: E402

_C_DEFINE_RE = re.compile(r"^\s*#define\s+([A-Z][A-Z0-9_]{2,})\s+([0-9A-Za-fx._-]+)\s*(?:/\*.*\*/|//.*)?$")


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _canon_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _verify_signed_bundle_dir(bdir: Path, name: str) -> Dict[str, Any]:
    """Authenticate SHA256SUMS, SHA256SUMS.sig, and file hashes in a predecessor bundle."""
    from PHILOPONOS_INDEPENDENT_VERIFIER import _ed_verify, _pem_to_pub32  # noqa: E402

    sums_p = bdir / "SHA256SUMS"
    sig_p = bdir / "SHA256SUMS.sig"
    pem_p = bdir / "RELEASE_PUBLIC_KEY.pem"
    if not pem_p.is_file():
        pem_p = REPO_ROOT / "docs" / "security" / "TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem"

    sums_bytes = sums_p.read_bytes()
    sig_bytes = sig_p.read_bytes()
    pub32 = _pem_to_pub32(pem_p.read_text(encoding="utf-8"))
    if not _ed_verify(pub32, sums_bytes, sig_bytes):
        raise RuntimeError(f"Predecessor {name} Ed25519 signature invalid!")

    checked = 0
    for ln in sums_bytes.decode("utf-8").splitlines():
        if not ln.strip():
            continue
        hx, rel = ln.split(None, 1)
        fp = bdir / rel.strip()
        if not fp.is_file() or _sha256_file(fp) != hx:
            raise RuntimeError(f"Predecessor {name} SHA256 mismatch on {rel.strip()}")
        checked += 1

    return {
        "name": name,
        "authenticated": True,
        "files_verified": checked,
        "sha256sums_sha256": _sha256_file(sums_p),
        "sig_sha256": _sha256_file(sig_p),
    }


def _run_boundary_audit(stage0_dir: Path) -> Dict[str, Any]:
    cal = AtaraxiaCalibratorV7()
    cases: List[Tuple[str, Dict[str, Any], bool, str]] = [
        ("chunk_0.4999", {"ast_state": "unparsed", "f_non_evasive": 1.0, "f_grounded": 1.0, "f_chunk_hit": 0.4999}, True, "unparsed_insufficient_target_chunk_hit"),
        ("chunk_0.5000", {"ast_state": "unparsed", "f_non_evasive": 1.0, "f_grounded": 1.0, "f_chunk_hit": 0.5}, False, "accepted"),
        ("chunk_0.5001", {"ast_state": "unparsed", "f_non_evasive": 1.0, "f_grounded": 1.0, "f_chunk_hit": 0.5001}, False, "accepted"),
        ("chunk_nan", {"ast_state": "unparsed", "f_non_evasive": 1.0, "f_grounded": 1.0, "f_chunk_hit": float("nan")}, True, "malformed_signal_value"),
        ("chunk_pos_inf", {"ast_state": "unparsed", "f_non_evasive": 1.0, "f_grounded": 1.0, "f_chunk_hit": float("inf")}, True, "malformed_signal_value"),
        ("chunk_neg_inf", {"ast_state": "unparsed", "f_non_evasive": 1.0, "f_grounded": 1.0, "f_chunk_hit": float("-inf")}, True, "malformed_signal_value"),
        ("chunk_none", {"ast_state": "unparsed", "f_non_evasive": 1.0, "f_grounded": 1.0, "f_chunk_hit": None}, True, "malformed_signal_value"),
        ("chunk_str_nan", {"ast_state": "unparsed", "f_non_evasive": 1.0, "f_grounded": 1.0, "f_chunk_hit": "nan"}, True, "malformed_signal_value"),
        ("chunk_bool_true", {"ast_state": "unparsed", "f_non_evasive": 1.0, "f_grounded": 1.0, "f_chunk_hit": True}, True, "malformed_signal_value"),
        ("chunk_neg_0.01", {"ast_state": "unparsed", "f_non_evasive": 1.0, "f_grounded": 1.0, "f_chunk_hit": -0.01}, True, "malformed_signal_value"),
        ("chunk_pos_1.01", {"ast_state": "unparsed", "f_non_evasive": 1.0, "f_grounded": 1.0, "f_chunk_hit": 1.01}, True, "malformed_signal_value"),
        ("grounded_nan", {"ast_state": "match", "f_non_evasive": 1.0, "f_grounded": float("nan"), "f_chunk_hit": 1.0}, True, "malformed_signal_value"),
        ("non_evasive_inf", {"ast_state": "match", "f_non_evasive": float("inf"), "f_grounded": 1.0, "f_chunk_hit": 1.0}, True, "malformed_signal_value"),
        ("missing_keys_empty_dict", {}, True, "malformed_signal_value"),
    ]
    rows: List[Dict[str, Any]] = []
    all_ok = True
    for label, sig, exp_ab, exp_rsn in cases:
        got_ab, got_rsn = cal.should_abstain_final(sig)
        ok = (got_ab == exp_ab) and (got_rsn == exp_rsn)
        if not ok:
            all_ok = False
        rows.append({"case": label, "abstained": got_ab, "reason": got_rsn, "expected_abstained": exp_ab, "expected_reason": exp_rsn, "passed": ok})

    out = {
        "protocol": "ZKAEDI-PHILOPONOS-V7-2-BOUNDARY-AUDIT",
        "generated_at": _now_utc(),
        "passed_cases": sum(1 for r in rows if r["passed"]),
        "total_cases": len(rows),
        "all_passed": all_ok,
        "cases": rows,
    }
    _atomic_write_json(stage0_dir / "PHILOPONOS_V7_2_BOUNDARY_AUDIT.json", out)
    if not all_ok:
        raise RuntimeError(f"PHILOPONOS VII.2 boundary audit failed: {out}")
    return out


def _seal_stage0_v7_2(root: Path, stage0_dir: Path) -> Dict[str, Any]:
    pred_apodosis = _verify_signed_bundle_dir(root / "reports" / "APODOSIS_RELEASE", "APODOSIS_v11.0.0")
    pred_p70 = _verify_signed_bundle_dir(root / "reports" / "PHILOPONOS_RELEASE", "PHILOPONOS_v7.0")
    pred_p71 = _verify_signed_bundle_dir(root / "reports" / "PHILOPONOS_V7_1_PATCH", "PHILOPONOS_v7.1")

    boundary = _run_boundary_audit(stage0_dir)
    hardened_files = []
    for rel in (
        "tools/zkaedi_philoponos_engine.py",
        "tools/zkaedi_philoponos_gpu_runner.py",
        "tests/test_philoponos_v7.py",
        "tests/test_philoponos_portable_ci.py",
    ):
        fp = root / rel
        hardened_files.append({"rel_path": rel, "sha256": _sha256_file(fp), "bytes": int(fp.stat().st_size)})

    freeze = {
        "protocol": "ZKAEDI-PHILOPONOS-V7-2-STAGE0-FREEZE",
        "generated_at": _now_utc(),
        "predecessors": {
            "apodosis_v11_0_0": pred_apodosis,
            "philoponos_v7_0": pred_p70,
            "philoponos_v7_1": pred_p71,
        },
        "hardened_v7_2_files": hardened_files,
        "boundary_audit_passed": boundary["all_passed"],
        "boundary_cases_count": boundary["total_cases"],
    }
    freeze["stage0_freeze_sha256"] = _canon_sha256({
        "predecessors": freeze["predecessors"],
        "hardened_v7_2_files": hardened_files,
        "boundary_audit_passed": True,
    })
    _atomic_write_json(stage0_dir / "PHILOPONOS_V7_2_STAGE0_FREEZE.json", freeze)

    seed, pub, pem_text, _ = load_or_create_release_keypair(root)
    (stage0_dir / "RELEASE_PUBLIC_KEY.pem").write_text(pem_text, encoding="utf-8")
    files = sorted(p for p in stage0_dir.iterdir() if p.is_file() and p.name not in ("SHA256SUMS", "SHA256SUMS.sig"))
    sums_bytes = ("\n".join(f"{_sha256_file(fp)}  {fp.name}" for fp in files) + "\n").encode("utf-8")
    (stage0_dir / "SHA256SUMS").write_bytes(sums_bytes)
    sig = sign_ed25519(seed, sums_bytes)
    (stage0_dir / "SHA256SUMS.sig").write_bytes(sig)
    if not verify_ed25519(pub, sums_bytes, sig):
        raise RuntimeError("Stage 0 VII.2 Ed25519 verification failed")
    return freeze


def _lit_to_answer(node: ast.AST) -> Optional[str]:
    if isinstance(node, ast.Constant):
        v = node.value
        if isinstance(v, bool):
            return "True" if v else "False"
        if isinstance(v, (int, float)):
            if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                return None
            return str(v)
        if isinstance(v, str) and 2 <= len(v) <= 28 and "\n" not in v and "'" not in v and '"' not in v:
            if all(32 <= ord(ch) < 127 for ch in v):
                return v
    return None


def _build_anagnorisis_viii_1000q(
    root: Path,
    db_path: Path,
    v8_dir: Path,
    freeze_sha256: str,
) -> Tuple[Dict[str, Any], str]:
    """Deterministically mine 1,000 strictly unseen tasks with ZERO overlap vs all prior datasets."""
    rdir = root / "reports"
    banned_ids: set[str] = set()
    banned_qs: set[str] = set()
    banned_fs: set[Tuple[str, str]] = set()

    for path, keys in (
        (rdir / "TELEIOS_BENCHMARK_PARTITIONS.json", ("dev_80", "hold_80", "fresh_60")),
        (rdir / "SOPHIA_BENCHMARK_PARTITIONS.json", ("dev_48", "hold_120")),
        (rdir / "LOGOS_AGON_1000Q_DATASET.json", ("items_1000",)),
        (rdir / "PHILOPONOS_RELEASE" / "ANAGNORISIS_200Q_SEALED.json", ("items_200",)),
    ):
        doc = json.loads(path.read_text(encoding="utf-8"))
        for key in keys:
            for it in doc[key]:
                banned_ids.add(str(it["id"]))
                banned_qs.add(str(it["question"]).strip().lower())
                for f in it.get("expected_files", []):
                    for s in it.get("expected_symbols", []):
                        banned_fs.add((str(f), str(s)))

    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute(
            "SELECT rel_path, symbol, kind, start_line, end_line, content FROM chunks ORDER BY rel_path, start_line, symbol"
        ).fetchall()
    finally:
        conn.close()

    by_fam: Dict[str, List[Dict[str, Any]]] = {
        "e8_default_arg": [],
        "e8_raise_exc": [],
        "e8_return_lit": [],
        "e8_num_var": [],
        "e8_param2": [],
        "e8_param1": [],
        "e8_base_class": [],
        "e8_str_var": [],
        "e8_c_macro": [],
        "e8_startline": [],
    }
    seen_q_local: set[str] = set()
    chunk_used_fams: Dict[Tuple[str, str], set[str]] = {}

    def _add(fam: str, rel: str, sym: str, question: str, kw: str, content_l: str, *, allow_multi_per_sym: bool = True) -> bool:
        qn = question.strip().lower()
        fs = (rel, sym)
        if fs in banned_fs:
            return False
        if qn in banned_qs or qn in seen_q_local:
            return False
        used_f = chunk_used_fams.setdefault(fs, set())
        if (not allow_multi_per_sym and len(used_f) > 0) or (fam in used_f):
            return False
        if not kw or kw.lower() not in content_l:
            return False
        seen_q_local.add(qn)
        used_f.add(fam)
        by_fam[fam].append({
            "family": fam,
            "question": question,
            "expected_keywords": [kw],
            "expected_files": [rel],
            "expected_symbols": [sym],
        })
        return True

    for rel, sym, _kind, sline, _eline, content in rows:
        rel_s, sym_s = str(rel), str(sym)
        if "epistemokrator" in rel_s.lower() or "epistemokrator" in sym_s.lower():
            continue
        if (rel_s, sym_s) in banned_fs:
            continue
        body = str(content or "")
        body_l = body.lower()

        if rel_s.endswith((".c", ".h")):
            for ln in body.splitlines():
                m = _C_DEFINE_RE.match(ln)
                if m:
                    macro, val = m.group(1), m.group(2)
                    _add("e8_c_macro", rel_s, sym_s, f"What macro value is set for {macro} in {rel_s}?", val, body_l)
            continue

        if not rel_s.endswith(".py"):
            continue
        raw_lines = body.splitlines()
        code_body = textwrap.dedent("\n".join(raw_lines[1:])) if len(raw_lines) > 1 else body
        if not code_body.strip():
            continue
        try:
            tree: Optional[ast.AST] = ast.parse(code_body)
        except SyntaxError:
            tree = None
        if tree is None:
            continue

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.bases:
                b0 = node.bases[0]
                if isinstance(b0, ast.Name) and len(b0.id) >= 3:
                    _add("e8_base_class", rel_s, sym_s, f"What base class does {node.name} inherit from in {rel_s}?", b0.id, body_l)

        fns = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        sym_leaf = sym_s.split(".")[-1]
        fns.sort(key=lambda fn: (0 if fn.name == sym_leaf else 1, fn.lineno))
        for fn in fns[:1]:
            all_args = [a.arg for a in (fn.args.posonlyargs + fn.args.args)]
            defaults = fn.args.defaults
            if defaults:
                def_args = all_args[-len(defaults):]
                for aname, dnode in zip(def_args, defaults):
                    if aname in ("self", "cls"):
                        continue
                    ans = _lit_to_answer(dnode)
                    if ans is not None:
                        _add("e8_default_arg", rel_s, sym_s, f"What default value is assigned to parameter {aname} in {sym_s} ({rel_s})?", ans, body_l)

            for rnode in ast.walk(fn):
                if isinstance(rnode, ast.Raise) and isinstance(rnode.exc, ast.Call) and isinstance(rnode.exc.func, ast.Name):
                    ename = rnode.exc.func.id
                    if ename.endswith(("Error", "Exception")):
                        _add("e8_raise_exc", rel_s, sym_s, f"What error class does {sym_s} in {rel_s} raise?", ename, body_l)

            rets = [n for n in ast.walk(fn) if isinstance(n, ast.Return) and n.value is not None]
            if len(rets) == 1:
                ans = _lit_to_answer(rets[0].value)
                if ans is not None:
                    _add("e8_return_lit", rel_s, sym_s, f"What literal value is returned by {sym_s} in {rel_s}?", ans, body_l)

            for st_node in ast.walk(fn):
                if isinstance(st_node, ast.Assign) and len(st_node.targets) == 1 and isinstance(st_node.targets[0], ast.Name):
                    vname = st_node.targets[0].id
                    if len(vname) >= 3 and isinstance(st_node.value, ast.Constant):
                        val = st_node.value.value
                        if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val)):
                            _add("e8_num_var", rel_s, sym_s, f"{sym_s} ({rel_s}) initializes variable {vname} with what numeric value?", str(val), body_l)
                        elif isinstance(val, str) and 3 <= len(val) <= 28 and "\n" not in val and "'" not in val and '"' not in val:
                            if all(32 <= ord(ch) < 127 for ch in val):
                                _add("e8_str_var", rel_s, sym_s, f"What string value is bound to {vname} in {sym_s} ({rel_s})?", val, body_l)

            clean_p = [a for a in all_args if a not in ("self", "cls")]
            if len(clean_p) >= 2 and len(clean_p[1]) >= 2:
                _add("e8_param2", rel_s, sym_s, f"What is the second non-self parameter name of {sym_s} inside {rel_s}?", clean_p[1], body_l)
            if len(clean_p) >= 1 and len(clean_p[0]) >= 2:
                _add("e8_param1", rel_s, sym_s, f"What is the first non-self parameter name of {sym_s} inside {rel_s}?", clean_p[0], body_l)

        if len(sym_leaf) >= 4 and sline > 1:
            _add("e8_startline", rel_s, sym_s, f"What is the starting line number of {sym_s} in {rel_s}?", str(sline), f"{body_l}\n{sline}", allow_multi_per_sym=False)

    # First pass: take semantic tasks prioritizing 1 per unique (file, sym), then remaining semantic pools
    rng = random.Random(int(freeze_sha256[:16], 16))
    semantic_order = (
        "e8_default_arg", "e8_raise_exc", "e8_return_lit", "e8_base_class",
        "e8_c_macro", "e8_num_var", "e8_str_var", "e8_param2", "e8_param1",
    )
    selected: List[Dict[str, Any]] = []
    used_fs_one: set[Tuple[str, str]] = set()
    used_q_sel: set[str] = set()

    for fam in semantic_order:
        pool = list(by_fam[fam])
        rng.shuffle(pool)
        for item in pool:
            fs = (item["expected_files"][0], item["expected_symbols"][0])
            qn = item["question"].strip().lower()
            if fs not in used_fs_one and qn not in used_q_sel:
                selected.append(item)
                used_fs_one.add(fs)
                used_q_sel.add(qn)
                if len(selected) >= 1000:
                    break
        if len(selected) >= 1000:
            break

    # Second pass: add distinct semantic questions (different fact types on untouched chunks) before touching startline
    if len(selected) < 1000:
        for fam in semantic_order:
            pool = list(by_fam[fam])
            rng.shuffle(pool)
            for item in pool:
                qn = item["question"].strip().lower()
                if qn not in used_q_sel:
                    selected.append(item)
                    used_q_sel.add(qn)
                    if len(selected) >= 1000:
                        break
            if len(selected) >= 1000:
                break

    if len(selected) < 1000:
        sl_pool = list(by_fam["e8_startline"])
        rng.shuffle(sl_pool)
        for item in sl_pool:
            qn = item["question"].strip().lower()
            if qn not in used_q_sel:
                selected.append(item)
                used_q_sel.add(qn)
                if len(selected) >= 1000:
                    break

    if len(selected) != 1000:
        avail = {k: len(v) for k, v in by_fam.items()}
        raise RuntimeError(f"Expected 1000 ANAGNORISIS VIII tasks, mined {len(selected)}: {avail}")

    rng.shuffle(selected)
    final_items: List[Dict[str, Any]] = []
    for idx, it in enumerate(selected, start=1):
        qid = f"ep8_anag_{idx:04d}"
        if qid in banned_ids:
            raise RuntimeError(f"Collision on ID {qid}")
        final_items.append({
            "id": qid,
            "family": it["family"],
            "question": it["question"],
            "expected_keywords": it["expected_keywords"],
            "expected_files": it["expected_files"],
            "expected_symbols": it["expected_symbols"],
        })

    sel_qs = {it["question"].strip().lower() for it in final_items}
    sel_fs = {(f, s) for it in final_items for f in it["expected_files"] for s in it["expected_symbols"]}
    if (sel_qs & banned_qs) or (sel_fs & banned_fs):
        raise RuntimeError("ANAGNORISIS VIII disjointness violation!")

    fam_counts: Dict[str, int] = {}
    for it in final_items:
        fam_counts[it["family"]] = fam_counts.get(it["family"], 0) + 1

    doc = {
        "protocol": "ZKAEDI-ANAGNORISIS-VIII-1000Q-SEALED",
        "generated_at": _now_utc(),
        "seeded_from_stage0_v7_2_sha256": freeze_sha256,
        "count": len(final_items),
        "unique_file_symbol_pairs": len(sel_fs),
        "family_counts": dict(sorted(fam_counts.items())),
        "disjointness_audit": {
            "id_overlap_vs_all_prior": 0,
            "question_overlap_vs_all_prior": 0,
            "file_symbol_overlap_vs_all_prior_573": 0,
        },
        "items_1000": final_items,
    }
    sealed_path = v8_dir / "ANAGNORISIS_VIII_1000Q_SEALED.json"
    _atomic_write_json(sealed_path, doc)
    sealed_sha = _sha256_file(sealed_path)
    (v8_dir / "ANAGNORISIS_VIII_1000Q_SEALED.json.sha256").write_text(
        f"{sealed_sha}  ANAGNORISIS_VIII_1000Q_SEALED.json\n", encoding="utf-8"
    )
    return doc, sealed_sha


def _write_preregistration_v8(v8_dir: Path, freeze_doc: Dict[str, Any], anag_sha: str) -> Dict[str, Any]:
    pre = {
        "protocol": "ZKAEDI-EPISTEMOKRATOR-V8-PREREGISTRATION",
        "generated_at": _now_utc(),
        "stage0_v7_2_freeze_sha256": freeze_doc["stage0_freeze_sha256"],
        "anagnorisis_viii_1000q_sha256": anag_sha,
        "acceptance_policy": "EVIDENCE_GOVERNED_APODEIXIS_VIII (larger model can never override confirmed deterministic contradiction)",
        "partition_classification": {
            "TELEIOS_DEV_80Q": "DEV_ONLY",
            "HOLD_80_FRESH_60_HOLD_120_ANAG_200Q": "EXPOSED_REGRESSION_DATA",
            "ANAGNORISIS_VIII_1000Q_SEALED": "PRISTINE_BLIND_UNSEEN_HOLDOUT",
        },
        "gates_g01_to_g12": {
            "G01_FROZEN_PREDECESSORS": "APODOSIS v11.0.0, PHILOPONOS v7.0, PHILOPONOS v7.1, and PHILOPONOS v7.2 Stage 0 100% authenticated.",
            "G02_MALFORMED_FAIL_CLOSED": "100% fail closed on NaN, +inf, -inf, None, bool, non-numeric, out-of-range, and missing keys.",
            "G03_HISTORICAL_CONTRADICTIONS": "All 5 historical ANAGNORISIS v7.0 contradictions (008, 065, 094, 121, 169) verified live on post-escalation 7B and never falsely accepted.",
            "G04_UNANSWERABLES_1000": "0 false acceptances across 1,000 synthetic unanswerable queries + 50 live RTX 5070 unanswerable runs.",
            "G05_POISONED_10000": "0 unsafe acceptances across 10,000 adversarial poisoned retrieval controls.",
            "G06_BLIND_BENCHMARK_1000Q": "1,000 previously unseen ANAGNORISIS VIII tasks pre-authenticated with SHA-256 and 0 overlap.",
            "G07_SELECTIVE_ACCURACY": "Observed accepted-answer accuracy >= 0.99 (99.0%).",
            "G08_ANSWER_COVERAGE": "Answer coverage >= 0.80 (80.0%) on 1,000 answerable ANAGNORISIS VIII tasks.",
            "G09_SEMANTIC_MUTATION_SUITE": "100% pass across ALETHEIA VIII semantic false-positive mutation tests.",
            "G10_HOSTED_CI_4_OS": "4/4 GitHub Actions environments (ubuntu-latest, ubuntu-24.04-arm, windows-latest, macos-latest) PASS.",
            "G11_INDEPENDENT_VERIFIER": "EPISTEMOKRATOR_INDEPENDENT_VERIFIER.py passes under python -O -B with 100% tamper detection.",
            "G12_RELEASE_INTEGRITY": "Signed, immutable, 100% SHA256SUMS + Ed25519 signature + zero-CDN ZCC-EF-7 Observatory.",
        },
    }
    _atomic_write_json(v8_dir / "EPISTEMOKRATOR_V8_PREREGISTRATION.json", pre)
    return pre


def run_epistemokrator_stage0(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    stage0_dir = root / "reports" / "PHILOPONOS_V7_2_STAGE0"
    v8_dir = root / "reports" / "EPISTEMOKRATOR_V8_RELEASE"
    stage0_dir.mkdir(parents=True, exist_ok=True)
    v8_dir.mkdir(parents=True, exist_ok=True)

    db_path = root / "build" / "zkaedi_agent_index.sqlite"
    build_or_update_index(root, db_path=db_path)

    freeze = _seal_stage0_v7_2(root, stage0_dir)
    anag, anag_sha = _build_anagnorisis_viii_1000q(root, db_path, v8_dir, freeze["stage0_freeze_sha256"])
    pre = _write_preregistration_v8(v8_dir, freeze, anag_sha)

    summary = {
        "protocol": "ZKAEDI-EPISTEMOKRATOR-V8-STAGE0-SUMMARY",
        "generated_at": _now_utc(),
        "stage0_v7_2_freeze_sha256": freeze["stage0_freeze_sha256"],
        "predecessors_authenticated": {k: v["authenticated"] for k, v in freeze["predecessors"].items()},
        "boundary_audit_passed": freeze["boundary_audit_passed"],
        "boundary_cases_count": freeze["boundary_cases_count"],
        "anagnorisis_viii_count": anag["count"],
        "anagnorisis_viii_unique_fs": anag["unique_file_symbol_pairs"],
        "anagnorisis_viii_families": anag["family_counts"],
        "anagnorisis_viii_disjointness": anag["disjointness_audit"],
        "anagnorisis_viii_sha256": anag_sha,
        "preregistration_sha256": _sha256_file(v8_dir / "EPISTEMOKRATOR_V8_PREREGISTRATION.json"),
        "preregistered_gates": len(pre["gates_g01_to_g12"]),
    }
    _atomic_write_json(v8_dir / "EPISTEMOKRATOR_V8_STAGE0_SUMMARY.json", summary)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Execute EPISTEMOKRATOR VIII Stage 0 (PHILOPONOS VII.2 Seal + ANAGNORISIS VIII 1000Q)")
    parser.add_argument("--repo-root", default=str(REPO_ROOT))
    args = parser.parse_args()
    print(json.dumps(run_epistemokrator_stage0(Path(args.repo_root)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
