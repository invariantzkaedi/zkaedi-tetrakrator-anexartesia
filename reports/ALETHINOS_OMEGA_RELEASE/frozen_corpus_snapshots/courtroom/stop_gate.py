"""stop_gate.py — Fail-closed AST Stop-Gate (MV-1..5, AV-1..4, NC-1..8, ZCC-EF-0).

Audits Python source and test files before Courtroom adjudication so stubbed
functions, tautological assertions, empty tests, skipped gates, shell exit-code
masking, mocks, sleep padding, silent exception swallowing, and returncode
spoofing force an unwaivable T0-00 HOLD verdict.
"""
from __future__ import annotations

import ast
import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class StopGateViolation:
    rule_id: str
    file_path: str
    line: int
    message: str


@dataclass
class StopGateReport:
    files_scanned: int
    violations: list[StopGateViolation] = field(default_factory=list)
    passed: bool = True
    sha256: str = ""
    rule_counts: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "files_scanned": self.files_scanned,
            "passed": self.passed,
            "violation_count": len(self.violations),
            "rule_counts": self.rule_counts,
            "sha256": self.sha256,
            "violations": [asdict(v) for v in self.violations],
        }


_MASK_TOKENS = ("|| true", "; true", "| true")


def _attr_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_attr_name(node.value)}.{node.attr}"
    return ""


def _strip_docstring(body: list[ast.stmt]) -> list[ast.stmt]:
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        return body[1:]
    return body


def _is_stub_body(body: list[ast.stmt]) -> bool:
    stmts = _strip_docstring(body)
    if len(stmts) != 1:
        return False
    only = stmts[0]
    if isinstance(only, ast.Pass):
        return True
    if (
        isinstance(only, ast.Expr)
        and isinstance(only.value, ast.Constant)
        and only.value.value is Ellipsis
    ):
        return True
    return False


def _has_abstract_or_overload_decorator(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for dec in fn.decorator_list:
        name = _attr_name(dec)
        if name.endswith("abstractmethod") or name.endswith("overload"):
            return True
    return False


def _is_skip_decorator(dec: ast.AST) -> bool:
    target = dec.func if isinstance(dec, ast.Call) else dec
    name = _attr_name(target)
    return name in ("unittest.skip", "pytest.mark.skip", "skip")


def _extract_constant_strings(node: ast.AST) -> list[str]:
    out: list[str] = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            out.append(sub.value)
    return out


class _StopGateVisitor(ast.NodeVisitor):
    def __init__(self, file_path: str) -> None:
        self.file_path = file_path
        self.violations: list[StopGateViolation] = []
        self._class_stack: list[ast.ClassDef] = []

    def _add(self, rule_id: str, line: int, msg: str) -> None:
        self.violations.append(StopGateViolation(rule_id, self.file_path, line, msg))

    def _in_protocol_or_exception(self) -> bool:
        if not self._class_stack:
            return False
        cls = self._class_stack[-1]
        for base in cls.bases:
            bname = _attr_name(base)
            if "Protocol" in bname or "Exception" in bname or "Error" in bname:
                return True
        return False

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._class_stack.append(node)
        self.generic_visit(node)
        self._class_stack.pop()

    def _check_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        for dec in node.decorator_list:
            if _is_skip_decorator(dec):
                self._add("MV-4", node.lineno, f"Unconditional skip decorator on '{node.name}'")

        if node.name.startswith("test_") and _is_stub_body(node.body):
            self._add("MV-3", node.lineno, f"Empty test method '{node.name}'")
        elif (
            _is_stub_body(node.body)
            and not _has_abstract_or_overload_decorator(node)
            and not self._in_protocol_or_exception()
            and node.name != "__init__"
        ):
            self._add("MV-1", node.lineno, f"Stub-only body in function '{node.name}'")

        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._check_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._check_function(node)

    def visit_Raise(self, node: ast.Raise) -> None:
        exc = node.exc
        is_nie = False
        if isinstance(exc, ast.Name) and exc.id == "NotImplementedError":
            is_nie = True
        elif isinstance(exc, ast.Call) and isinstance(exc.func, ast.Name) and exc.func.id == "NotImplementedError":
            is_nie = True
        if is_nie:
            self._add("MV-1", node.lineno, "NotImplementedError stub detected")
        self.generic_visit(node)

    def visit_Assert(self, node: ast.Assert) -> None:
        test = node.test
        if isinstance(test, ast.Constant) and test.value in (True, 1):
            self._add("MV-2", node.lineno, "Tautological constant assertion (assert True/1)")
        elif (
            isinstance(test, ast.Compare)
            and len(test.ops) == 1
            and isinstance(test.ops[0], (ast.Eq, ast.Is))
            and ast.dump(test.left) == ast.dump(test.comparators[0])
        ):
            self._add("MV-2", node.lineno, "Tautological self-comparison assertion")
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            if alias.name == "unittest.mock" or alias.name.endswith(".mock"):
                self._add("AV-1", node.lineno, f"Prohibited mock import '{alias.name}'")
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        mod = node.module or ""
        if "unittest.mock" in mod or mod == "mock":
            self._add("AV-1", node.lineno, f"Prohibited mock import from '{mod}'")
        for alias in node.names:
            if alias.name in ("MagicMock", "Mock", "patch"):
                self._add("AV-1", node.lineno, f"Prohibited mock symbol '{alias.name}'")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        full = _attr_name(node.func)
        short = node.func.attr if isinstance(node.func, ast.Attribute) else (
            node.func.id if isinstance(node.func, ast.Name) else ""
        )

        # MV-2: self.assertTrue(True) / self.assertEqual(x, x)
        if short == "assertTrue" and node.args:
            arg0 = node.args[0]
            if isinstance(arg0, ast.Constant) and arg0.value in (True, 1):
                self._add("MV-2", node.lineno, "Tautological assertTrue(True)")
        elif short == "assertEqual" and len(node.args) >= 2:
            if ast.dump(node.args[0]) == ast.dump(node.args[1]):
                self._add("MV-2", node.lineno, "Tautological assertEqual(x, x)")

        # MV-4: programmatic skipTest / pytest.skip
        if short == "skipTest" or full == "pytest.skip":
            self._add("MV-4", node.lineno, f"Unconditional skip call '{full}'")

        # MV-5: shell exit-code masking inside subprocess/os.system calls
        if full.startswith("subprocess.") or full == "os.system":
            for arg in list(node.args) + [kw.value for kw in node.keywords]:
                for text in _extract_constant_strings(arg):
                    if any(tok in text for tok in _MASK_TOKENS):
                        self._add("MV-5", node.lineno, f"Shell exit-code masking in '{full}' command")

        # AV-1: MagicMock / Mock instantiation
        if short in ("MagicMock", "Mock") or full.endswith(".patch"):
            self._add("AV-1", node.lineno, f"Prohibited mock call '{full}'")

        # AV-2: synthetic sleep padding
        if full == "time.sleep" or short == "sleep":
            self._add("AV-2", node.lineno, "Synthetic time.sleep padding detected")

        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
            self._add("AV-3", node.lineno, "Silent exception swallowing (except: pass)")
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        for tgt in node.targets:
            if isinstance(tgt, ast.Attribute) and tgt.attr == "returncode":
                if isinstance(node.value, ast.Constant) and node.value.value == 0:
                    self._add("AV-4", node.lineno, "Return-code spoofing (.returncode = 0)")
        self.generic_visit(node)


def scan_source(source: str, file_path: str = "<memory>") -> list[StopGateViolation]:
    """Parse and audit a single Python source string against MV-1..5 and AV-1..4."""
    tree = ast.parse(source, filename=file_path)
    visitor = _StopGateVisitor(file_path=file_path)
    visitor.visit(tree)
    return visitor.violations


def default_canonical_paths(repo_root: Path) -> list[Path]:
    """Return all canonical Python modules across courtroom/, tools/, tests/, tumbler_gate/, and src/."""
    paths: list[Path] = []
    crt_dir = repo_root / "courtroom"
    if crt_dir.exists():
        paths.extend(sorted(crt_dir.glob("*.py")))
    for folder in ("tools", "tests", "tumbler_gate"):
        d = repo_root / folder
        if d.exists():
            paths.extend(sorted(d.glob("*.py")))
    src_dir = repo_root / "src"
    if src_dir.exists():
        paths.extend(sorted(src_dir.rglob("*.py")))
    return paths


def scan_paths(paths: list[Path], exclude_names: set[str] | None = None) -> StopGateReport:
    """Scan a collection of Python files or directories recursively."""
    excluded = exclude_names or set()
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            files.extend(sorted(p.rglob("*.py")))
        elif p.is_file() and p.suffix == ".py":
            files.append(p)

    unique_files: list[Path] = []
    seen: set[Path] = set()
    for f in files:
        rf = f.resolve()
        if rf.name in excluded or rf in seen:
            continue
        seen.add(rf)
        unique_files.append(rf)

    violations: list[StopGateViolation] = []
    for f in unique_files:
        text = f.read_text(encoding="utf-8", errors="replace")
        violations.extend(scan_source(text, file_path=str(f)))

    counts: dict[str, int] = {}
    for v in violations:
        counts[v.rule_id] = counts.get(v.rule_id, 0) + 1

    payload = {
        "files_scanned": len(unique_files),
        "violations": [asdict(v) for v in violations],
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
    return StopGateReport(
        files_scanned=len(unique_files),
        violations=violations,
        passed=len(violations) == 0,
        sha256=digest,
        rule_counts=counts,
    )


def run_negative_controls() -> dict[str, Any]:
    """Run adversarial negative controls NC-1..8 and verify CourtSession forces HOLD."""
    from datetime import datetime, timezone
    from courtroom import CourtSession
    from invariant_compiler import Evidence, ReleaseCase, Status, TumblerStatus, Verdict

    fixtures: list[tuple[str, str, str]] = [
        ("NC-1", "MV-1", "def stub_fn():\n    raise NotImplementedError('todo')\n"),
        ("NC-2", "MV-2", "def check():\n    assert True\n"),
        ("NC-3", "MV-3", "def test_empty():\n    pass\n"),
        ("NC-4", "MV-4", "import unittest\n@unittest.skip('skip')\ndef test_x():\n    assert 1 == 2\n"),
        ("NC-5", "MV-5", "import subprocess\nsubprocess.run('pytest || true', shell=True)\n"),
        ("NC-6", "AV-1", "from unittest.mock import MagicMock\nm = MagicMock()\n"),
        ("NC-7", "AV-2", "import time\ntime.sleep(0.5)\n"),
        ("NC-8", "AV-3", "try:\n    x = 1 / 0\nexcept ZeroDivisionError:\n    pass\n"),
    ]

    controls: list[dict[str, Any]] = []
    for nc_id, expected_rule, src in fixtures:
        hits = scan_source(src, file_path=f"<{nc_id}>")
        matched = any(h.rule_id == expected_rule for h in hits)
        controls.append({
            "id": nc_id,
            "expected_rule": expected_rule,
            "detected_rules": [h.rule_id for h in hits],
            "passed": matched,
        })

    # Verify CourtSession forces HOLD when T0-00 Stop-Gate fails even if T1 is seated
    bad_case = ReleaseCase(
        id="nc-stop-gate-hold",
        risk="medium",
        tumblers=[
            TumblerStatus(tier="T0-00", invariant="Stop-Gate AST Audit", status=Status.PARTIAL),
            TumblerStatus(tier="T1-01", invariant="Other Check", status=Status.SEATED, evidence_ids=["ev1"]),
        ],
        evidence={
            "ev1": Evidence(id="ev1", type="cmd", claim_supported="other ok", quality=5),
        },
    )
    now = datetime.now(timezone.utc)
    sess = CourtSession(case=bad_case)
    brief = sess.indict(now=now)
    sess.plan_defense(brief, now=now)
    verdict = sess.adjudicate(now=now)
    courtroom_forced_hold = verdict == Verdict.HOLD

    passed_count = sum(1 for c in controls if c["passed"])
    all_passed = (passed_count == len(controls)) and courtroom_forced_hold
    return {
        "passed": passed_count,
        "total": len(controls),
        "courtroom_forced_hold": courtroom_forced_hold,
        "all_passed": all_passed,
        "controls": controls,
    }


def make_stop_gate_tumbler_and_evidence(
    report: StopGateReport,
    nc_result: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Build unwaivable T0-00 tumbler dict and optional quality-5 evidence dict."""
    ok = report.passed and bool(nc_result.get("all_passed"))
    tumbler = {
        "tier": "T0-00",
        "invariant": "Fail-Closed Stop-Gate AST Audit (MV-1..5, AV-1..4, NC-1..8)",
        "status": "seated" if ok else "partial",
        "evidence_ids": ["ev_stop_gate"] if ok else [],
        "note": (
            f"files={report.files_scanned}, violations={len(report.violations)}, "
            f"nc={nc_result.get('passed', 0)}/{nc_result.get('total', 0)}"
        ),
    }
    if not ok:
        return tumbler, None
    ev = {
        "id": "ev_stop_gate",
        "type": "cmd",
        "claim_supported": "Zero MV-1..5 / AV-1..4 violations and 8/8 negative controls caught",
        "command": "python courtroom/audit_cli.py stop-gate && python courtroom/audit_cli.py negative-controls",
        "result": (
            f"PASS ({report.files_scanned} files, 0 violations, "
            f"{nc_result['passed']}/{nc_result['total']} NC caught)"
        ),
        "artifact": f"courtroom/stop_gate.py#sha256:{report.sha256[:16]}",
        "quality": 5,
    }
    return tumbler, ev
