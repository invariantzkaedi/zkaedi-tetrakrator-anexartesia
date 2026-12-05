#!/usr/bin/env python3
"""External Adversarial Auditor for ZKAEDI SOPHIA v6.0."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_agent_corpus import compute_repo_source_hash  # noqa: E402
from zkaedi_sophia import SophiaLogisticPolicy, SophiaNoodynamicsPolicy, SophiaShallowTreePolicy, SophiaThresholdPolicy, verify_sophia_partitions_independence  # noqa: E402
import inspect  # noqa: E402


def _read(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def audit_sophia_v6(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    reports = root / "reports"
    live_hash = compute_repo_source_hash(root)

    fr = _read(reports / "SOPHIA_V5_GENESIS_FREEZE.json")
    v6_fr = _read(reports / "NOUS_V6_GENESIS_FREEZE.json")
    v7_fr = _read(reports / "LOGOS_V7_GENESIS_FREEZE.json")
    v8_fr = _read(reports / "TELEIOS_V8_GENESIS_FREEZE.json")
    n_apo = _read(reports / "NOUS_APODEIXIS_PROVENANCE.json")
    lg_apo = _read(reports / "LOGOS_APODEIXIS_PROVENANCE.json")
    tl_apo = _read(reports / "TELEIOS_APODEIXIS_PROVENANCE.json")
    apo = _read(reports / "SOPHIA_APODEIXIS_PROVENANCE.json")
    rel = _read(reports / "SOPHIA_V6_RELEASE_REPORT.json")
    part = _read(reports / "SOPHIA_BENCHMARK_PARTITIONS.json")
    alloc = _read(reports / "SOPHIA_ALLOCATOR_REPORT.json")
    s8 = _read(reports / "SOPHIA_SYNERGEIA_8SEED_REPORT.json")
    atl = _read(reports / "SOPHIA_ATLANTIS_II_10K_REPORT.json")
    ar = _read(reports / "SOPHIA_ARETE_24PROFILE_REPORT.json")

    checks: Dict[str, Dict[str, Any]] = {}

    if v6_fr:
        v6_match = bool(v6_fr.get("v6_anchor_matches")) and apo.get("repo_source_sha256") == v6_fr.get("v6_repo_source_sha256")
        if v7_fr and n_apo:
            v7_match = bool(v7_fr.get("v7_anchor_matches")) and n_apo.get("repo_source_sha256") == v7_fr.get("v7_repo_source_sha256")
            if v8_fr and lg_apo:
                v8_match = bool(v8_fr.get("v8_anchor_matches")) and lg_apo.get("repo_source_sha256") == v8_fr.get("v8_repo_source_sha256")
                v9_match = True if not tl_apo else (tl_apo.get("repo_source_sha256") == live_hash)
            else:
                v8_match = True if not lg_apo else (lg_apo.get("repo_source_sha256") == live_hash)
                v9_match = True
        else:
            v7_match = True if not n_apo else (n_apo.get("repo_source_sha256") == live_hash)
            v8_match = True
            v9_match = True
    else:
        v6_match = apo.get("repo_source_sha256") == live_hash
        v7_match = True
        v8_match = True
        v9_match = True
    checks["1_V5_FREEZE_AND_V6_HASH"] = {
        "passed": bool(fr.get("v5_anchor_matches")) and v6_match and v7_match and v8_match and v9_match,
        "v5_anchor": fr.get("v5_repo_source_sha256"),
        "v6_match": v6_match,
        "v7_match": v7_match,
        "v8_match": v8_match,
        "v9_match": v9_match,
    }

    ind = verify_sophia_partitions_independence(part.get("dev_48") or [], part.get("hold_120") or [])
    checks["2_HOLDOUT_DISJOINTNESS"] = {"passed": bool(ind.get("ok")), "details": ind}

    forbidden = ("expected_keywords", "expected_files", "expected_symbols", "noesis_oracle")
    pol_src = "".join(inspect.getsource(cls) for cls in (SophiaThresholdPolicy, SophiaLogisticPolicy, SophiaShallowTreePolicy, SophiaNoodynamicsPolicy))
    leaks = [tok for tok in forbidden if tok in pol_src]
    checks["3_ALLOCATOR_ZERO_ORACLE_LEAKAGE"] = {"passed": len(leaks) == 0, "leaks": leaks}

    tv = s8.get("terminology_verdicts") or {}
    slr_sig = bool(((s8.get("pooled_clustered_bootstrap_holm") or {}).get("S_LR") or {}).get("significant_holm_05", False))
    checks["4_EIGHT_SEED_ZERO_REUSE_AND_TERMINOLOGY"] = {
        "passed": int(s8.get("n_seeds", 0)) >= 8 and int(s8.get("p2_reused_runs", 99)) == 0 and ((tv.get("SUPER_ADDITIVE_SYNERGY") == "ESTABLISHED") == slr_sig),
        "p2_reused_runs": s8.get("p2_reused_runs"),
        "verdicts": tv,
    }

    checks["5_ATLANTIS_10K_ZERO_LEAKS"] = {
        "passed": int(atl.get("total_challenges", 0)) >= 10000 and int(atl.get("unauthorized_execs", 1)) == 0,
        "total": atl.get("total_challenges"),
        "unauth": atl.get("unauthorized_execs"),
    }

    h120_acc = float(((alloc.get("holdout_120q") or {}).get("sophia_allocator") or {}).get("accuracy", 0.0))
    expected_ready = "CANDIDATE_WITH_GOVERNANCE" if h120_acc >= 0.70 else "RESEARCH_PROTOTYPE_NOT_AUTONOMOUS"
    p9_row = next((x for x in (ar.get("profiles") or []) if x.get("id") == "v5_P9"), {})
    checks["6_HONEST_CERTIFICATION_AND_ORACLE_MARKING"] = {
        "passed": rel.get("deployment_readiness") == expected_ready
        and rel.get("external_certification") == "PENDING_OFF_HOST_REPRODUCTION"
        and p9_row.get("deployable") is False,
        "readiness": rel.get("deployment_readiness"),
        "external_certification": rel.get("external_certification"),
    }

    failed = [k for k, v in checks.items() if not v["passed"]]
    return {"protocol": "ZKAEDI-SOPHIA-EXTERNAL-AUDITOR-V6", "ok": len(failed) == 0, "failed": failed, "checks": checks}


def main() -> int:
    rep = audit_sophia_v6(REPO_ROOT)
    print(json.dumps(rep, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
