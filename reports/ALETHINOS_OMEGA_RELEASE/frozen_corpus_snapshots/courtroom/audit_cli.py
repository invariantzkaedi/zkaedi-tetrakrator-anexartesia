"""audit_cli.py — Reverse Tumbler Courtroom CLI.

Subcommands:

    audit <case.json> [--ledger <path>]
        Run Prosecutor → Defense → Marshal on a case JSON.
        Print indictment, plan, verdict.
        Optionally persist the ledger.

    fuzz <case.json> [-n N] [--seed S]
        Run the differential fuzzer against a case.
        Reports invariance violations.

    verify-ledger <path.jsonl>
        Verify the hash chain of a persisted ledger.

Exit codes:
    0  SHIP
    1  SHIP_WITH_RISK_ACCEPTANCE
    2  HOLD
    3  ROLLBACK_OR_CONTAIN
    4  CLI / parsing / I/O error
"""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

from case_schema import CaseSchemaError, load_case
from invariant_compiler import Evidence, Status, TumblerStatus, Verdict
from ledger_store import LedgerStoreError, PersistedLedger, load, save
from release_energy import (
    energy_of,
    evolve_H,
    fuzz_case,
    fuzz_case_multiseed,
    fuzz_case_recursive,
)
from stop_gate import (
    default_canonical_paths,
    run_negative_controls,
    scan_paths,
)

from courtroom import CourtSession

_VERDICT_EXIT_CODE = {
    Verdict.SHIP: 0,
    Verdict.SHIP_WITH_RISK_ACCEPTANCE: 1,
    Verdict.HOLD: 2,
    Verdict.ROLLBACK_OR_CONTAIN: 3,
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def cmd_audit(args) -> int:
    case = load_case(args.case)
    if getattr(args, "stop_gate", None):
        sg_paths = [Path(p) for p in args.stop_gate]
        sg_report = scan_paths(sg_paths)
        print(
            f"stop_gate: {sg_report.files_scanned} files, "
            f"{len(sg_report.violations)} violations -> "
            f"{'PASS' if sg_report.passed else 'FAIL'}"
        )
        for v in sg_report.violations[:10]:
            print(f"  ! [{v.rule_id}] {v.file_path}:{v.line} — {v.message}")
        if sg_report.passed:
            ev_id = "ev_cli_stop_gate"
            case.evidence[ev_id] = Evidence(
                id=ev_id,
                type="cmd",
                claim_supported="Stop-Gate AST scan passed with 0 violations",
                command=f"audit_cli stop-gate {' '.join(args.stop_gate)}",
                result=f"PASS ({sg_report.files_scanned} files)",
                artifact=f"stop-gate#sha256:{sg_report.sha256[:16]}",
                quality=5,
            )
            t00 = TumblerStatus(
                tier="T0-00",
                invariant="Fail-Closed Stop-Gate AST Audit",
                status=Status.SEATED,
                evidence_ids=[ev_id],
                note=f"files={sg_report.files_scanned}, violations=0",
            )
        else:
            t00 = TumblerStatus(
                tier="T0-00",
                invariant="Fail-Closed Stop-Gate AST Audit",
                status=Status.PARTIAL,
                evidence_ids=[],
                note=f"violations={len(sg_report.violations)}",
            )
        case.tumblers.insert(0, t00)

    print(f"case:    {case.id}  (risk={case.risk})")
    print(f"tumblers: {len(case.tumblers)},  evidence: {len(case.evidence)}")

    if args.ledger:
        # Use a PersistedLedger so the session is durable.
        pl = PersistedLedger(args.ledger)
        session = CourtSession(case=case, ledger=pl.underlying)
        # Replace session ledger appends with the persisted one.
        # Since CourtSession appends via self.ledger directly, swap:
        session.ledger = pl.underlying
        # Note: PersistedLedger.append goes through ReleaseLedger.append +
        # mirrors to disk. The session calls ReleaseLedger.append directly
        # via self.ledger.append, which won't mirror. We work around by
        # snapshotting after each step.
    else:
        session = CourtSession(case=case)
        pl = None

    now = _now()

    # 1. Indict.
    brief = session.indict(now=now)
    print()
    print("=== INDICTMENT ===")
    print(f"  {brief.summary}")
    for c in brief.charges:
        print(f"  • [{c.tier}] {c.invariant}  (severity {c.severity})  — {c.reason}")

    # 2. Defense plan.
    plan = session.plan_defense(brief, now=now)
    print()
    print("=== DEFENSE PLAN ===")
    print(f"  {plan.note}")
    for a in plan.actions:
        print(f"  • {a.kind.value:24} [{a.target_tier}] {a.target_invariant}")
        if a.required_artifact:
            print(f"      need:    {a.required_artifact}")

    # 3. Adjudicate.
    verdict = session.adjudicate(now=now)

    # 4. Energy.
    e = energy_of(case, now=now)

    print()
    print("=== VERDICT ===")
    print(f"  verdict:        {verdict.value}")
    print(f"  release_energy: {e:.1f}  (0.0 = SHIP-ready)")

    # If --ledger given, persist now (snapshot whole chain).
    if args.ledger:
        try:
            save(session.ledger, args.ledger)
            print(f"  ledger saved:   {args.ledger} "
                  f"({len(session.ledger.entries)} entries)")
        except LedgerStoreError as ex:
            print(f"  ledger ERROR:   {ex}", file=sys.stderr)

    return _VERDICT_EXIT_CODE[verdict]


def _emit_recursive_fuzz(report, *, as_json: bool, out_json: str | None) -> int:
    if out_json:
        out_path = Path(out_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    if as_json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print()
        print(report)
        print(f"  verdicts: {report.verdict_counts}")
        print(f"  depths  : {report.depth_counts}")
        print(f"  energy  : min={report.min_energy:.1f} mean={report.mean_energy:.2f} max={report.max_energy:.1f}")
        if out_json:
            print(f"  receipt : {out_json}")
    return 0 if report.ok else 5


def _run_recursive_fuzz_for_args(case, args):
    seeds_count = max(1, int(getattr(args, "seeds", 1)))
    if seeds_count > 1:
        seed_list = [args.seed + i for i in range(seeds_count)]
        return fuzz_case_multiseed(
            case,
            seeds=seed_list,
            max_depth=args.depth,
            branching=args.branching,
            max_concurrency=args.concurrency,
            max_nodes=args.max_nodes,
            now=_now(),
        )
    return fuzz_case_recursive(
        case,
        max_depth=args.depth,
        branching=args.branching,
        max_concurrency=args.concurrency,
        max_nodes=args.max_nodes,
        seed=args.seed,
        now=_now(),
    )


def cmd_fuzz(args) -> int:
    case = load_case(args.case)
    if getattr(args, "recursive", False):
        report = _run_recursive_fuzz_for_args(case, args)
        return _emit_recursive_fuzz(report, as_json=bool(args.json), out_json=args.out_json)
    print(f"fuzzing case: {case.id}")
    print(f"  perturbations: {args.n},  seed: {args.seed}")
    report = fuzz_case(case, n_perturbations=args.n, seed=args.seed,
                       now=_now())
    print()
    print(report)
    return 0 if report.ok else 5


def cmd_fuzz_async(args) -> int:
    case = load_case(args.case)
    seeds_count = max(1, int(getattr(args, "seeds", 1)))
    if not args.json:
        print(
            f"recursive async fuzzing case: {case.id} "
            f"(depth={args.depth}, branching={args.branching}, "
            f"concurrency={args.concurrency}, max_nodes={args.max_nodes}, "
            f"seed={args.seed}, seeds={seeds_count})"
        )
    report = _run_recursive_fuzz_for_args(case, args)
    return _emit_recursive_fuzz(report, as_json=bool(args.json), out_json=args.out_json)


def cmd_verify_ledger(args) -> int:
    try:
        ledger = load(args.path)
    except LedgerStoreError as ex:
        print(f"ledger LOAD FAILED: {ex}", file=sys.stderr)
        return 4
    ok, reason = ledger.verify()
    print(f"path:    {args.path}")
    print(f"entries: {len(ledger.entries)}")
    print(f"head:    {ledger.head_hash[:16]}...")
    print(f"verify:  {ok} ({reason})")
    return 0 if ok else 4


def cmd_evolve(args) -> int:
    case = load_case(args.case)
    e = energy_of(case, now=_now())
    traj = evolve_H(H_base=e, steps=args.steps, eta=args.eta,
                    gamma=args.gamma, beta=args.beta,
                    sigma=args.sigma, seed=args.seed)
    print(f"H_0 = {traj.H_base:.2f}")
    print(f"H_T = {traj.converged_value:.2f}  (T={args.steps})")
    print(f"stable: {traj.stable}")
    if args.show:
        for i, h in enumerate(traj.H_series):
            print(f"  t={i:3}  H={h:.4f}")
    return 0


def cmd_stop_gate(args) -> int:
    repo_root = Path(__file__).resolve().parent.parent
    paths = [Path(p) for p in args.paths] if args.paths else default_canonical_paths(repo_root)
    report = scan_paths(paths)
    print(f"stop-gate: scanned {report.files_scanned} files, violations={len(report.violations)}, sha256={report.sha256[:16]}...")
    for v in report.violations[:25]:
        print(f"  [{v.rule_id}] {v.file_path}:{v.line} — {v.message}")
    return 0 if report.passed else 2


def cmd_negative_controls(_args) -> int:
    res = run_negative_controls()
    for c in res["controls"]:
        flag = "PASS" if c["passed"] else "FAIL"
        print(f"[{flag}] {c['id']} expected={c['expected_rule']} detected={c['detected_rules']}")
    print(f"courtroom_forced_hold={res['courtroom_forced_hold']}")
    print(f"negative-controls: {res['passed']}/{res['total']} passed, all_passed={res['all_passed']}")
    return 0 if res["all_passed"] else 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="audit_cli",
        description="Reverse Tumbler Courtroom CLI",
    )
    sp = p.add_subparsers(dest="cmd", required=True)

    a = sp.add_parser("audit", help="Run a release audit")
    a.add_argument("case", help="path to case JSON")
    a.add_argument("--ledger", help="persist ledger to this JSONL path")
    a.add_argument("--stop-gate", action="append", default=[],
                   help="run Stop-Gate AST scan on path before adjudication (repeatable)")
    a.set_defaults(fn=cmd_audit)

    sg = sp.add_parser("stop-gate", help="Run fail-closed AST Stop-Gate scan (MV-1..5, AV-1..4)")
    sg.add_argument("paths", nargs="*", help="files or directories to scan (default: canonical repo)")
    sg.set_defaults(fn=cmd_stop_gate)

    nc = sp.add_parser("negative-controls", help="Run adversarial Stop-Gate negative controls NC-1..8")
    nc.set_defaults(fn=cmd_negative_controls)

    f = sp.add_parser("fuzz", help="Run the differential fuzzer on a case")
    f.add_argument("case", help="path to case JSON")
    f.add_argument("-n", type=int, default=200,
                   help="random perturbations (default 200)")
    f.add_argument("--seed", type=int, default=0)
    f.add_argument("--recursive", action="store_true",
                   help="run recursive async tree fuzzer instead of flat loop")
    f.add_argument("--depth", type=int, default=4)
    f.add_argument("--branching", type=int, default=3)
    f.add_argument("--concurrency", type=int, default=16)
    f.add_argument("--max-nodes", type=int, default=512)
    f.add_argument("--seeds", type=int, default=1, help="concurrent multi-seed trees")
    f.add_argument("--json", action="store_true", help="emit JSON report")
    f.add_argument("--out-json", default=None, help="write JSON receipt path")
    f.set_defaults(fn=cmd_fuzz)

    fa = sp.add_parser("fuzz-async", help="Run the recursive async differential fuzzer on a case")
    fa.add_argument("case", help="path to case JSON")
    fa.add_argument("--depth", type=int, default=4)
    fa.add_argument("--branching", type=int, default=3)
    fa.add_argument("--concurrency", type=int, default=16)
    fa.add_argument("--max-nodes", type=int, default=512)
    fa.add_argument("--seed", type=int, default=0)
    fa.add_argument("--seeds", type=int, default=1, help="concurrent multi-seed trees")
    fa.add_argument("--json", action="store_true", help="emit JSON report")
    fa.add_argument("--out-json", default=None, help="write JSON receipt path")
    fa.set_defaults(fn=cmd_fuzz_async)

    v = sp.add_parser("verify-ledger", help="Verify a persisted ledger")
    v.add_argument("path", help="path to JSONL ledger")
    v.set_defaults(fn=cmd_verify_ledger)

    e = sp.add_parser("evolve",
                      help="Run PRIME Hamiltonian recursion on case energy")
    e.add_argument("case", help="path to case JSON")
    e.add_argument("--steps", type=int, default=64)
    e.add_argument("--eta", type=float, default=0.4)
    e.add_argument("--gamma", type=float, default=0.3)
    e.add_argument("--beta", type=float, default=0.1)
    e.add_argument("--sigma", type=float, default=0.05)
    e.add_argument("--seed", type=int, default=42)
    e.add_argument("--show", action="store_true",
                   help="print full trajectory")
    e.set_defaults(fn=cmd_evolve)

    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.fn(args)
    except CaseSchemaError as ex:
        print(f"case schema error: {ex}", file=sys.stderr)
        return 4
    except FileNotFoundError as ex:
        print(f"file not found: {ex}", file=sys.stderr)
        return 4
    except Exception:  # last-resort tracebacks for the CLI
        traceback.print_exc()
        return 4


if __name__ == "__main__":
    sys.exit(main())
