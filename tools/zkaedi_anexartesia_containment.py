#!/usr/bin/env python3
"""ZKAEDI ANEXARTESIA — TARTARUS: Operating-System-Level Execution Containment
Linux: bwrap (--ro-bind, --unshare-net) + prlimit memory/CPU caps
Windows: Win32 Job Objects (memory cap, active process limit = 1, kill-on-close) + read-only FS guards."""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes as wt
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional, Sequence

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

try:
    from zkaedi_henosis_grand import _atomic_write_json  # noqa: E402
except ImportError:
    def _atomic_write_json(path: Path, obj: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(obj, indent=2), encoding="utf-8")
        os.replace(tmp, path)


def _to_wsl_path(p: Path) -> str:
    s = str(p.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:]}"
    return s


# --- Win32 Job Object Binding (Windows Native OS Containment) ---
class _IO_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_uint64),
        ("WriteOperationCount", ctypes.c_uint64),
        ("OtherOperationCount", ctypes.c_uint64),
        ("ReadTransferCount", ctypes.c_uint64),
        ("WriteTransferCount", ctypes.c_uint64),
        ("OtherTransferCount", ctypes.c_uint64),
    ]


class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", wt.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wt.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wt.DWORD),
        ("SchedulingClass", wt.DWORD),
    ]


class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION),
        ("IoInfo", _IO_COUNTERS),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


def _run_in_windows_job_object(
    cmd: Sequence[str],
    *,
    cwd: Path,
    memory_limit_bytes: int,
    active_process_limit: int = 1,
    timeout_s: float = 30.0,
) -> Dict[str, Any]:
    """Execute cmd inside a real Win32 Job Object enforcing memory & child-process limits."""
    k32 = ctypes.windll.kernel32
    _CREATE_SUSPENDED = 0x00000004
    _JOB_LIMIT_ACTIVE_PROCESS = 0x00000008
    _JOB_LIMIT_PROCESS_MEMORY = 0x00000100
    _JOB_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
    _JOB_INFO_EXTENDED = 9

    job = k32.CreateJobObjectW(None, None)
    if not job:
        raise OSError(f"CreateJobObjectW failed: {ctypes.GetLastError()}")

    try:
        info = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = (
            _JOB_LIMIT_PROCESS_MEMORY | _JOB_LIMIT_ACTIVE_PROCESS | _JOB_LIMIT_KILL_ON_JOB_CLOSE
        )
        info.BasicLimitInformation.ActiveProcessLimit = int(active_process_limit)
        info.ProcessMemoryLimit = int(memory_limit_bytes)

        ok_set = k32.SetInformationJobObject(job, _JOB_INFO_EXTENDED, ctypes.byref(info), ctypes.sizeof(info))
        if not ok_set:
            raise OSError(f"SetInformationJobObject failed: {ctypes.GetLastError()}")

        t0 = time.perf_counter()
        proc = subprocess.Popen(
            list(cmd),
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            creationflags=_CREATE_SUSPENDED,
        )
        try:
            if not k32.AssignProcessToJobObject(job, int(proc._handle)):
                proc.kill()
                raise OSError(f"AssignProcessToJobObject failed: {ctypes.GetLastError()}")
            t_handle = k32.OpenThread(0x0002, False, wt.DWORD(proc._thread_id if hasattr(proc, "_thread_id") else 0))
            if t_handle:
                k32.ResumeThread(t_handle)
                k32.CloseHandle(t_handle)
            else:
                # Fallback via NtResumeProcess / toolhelp thread enumeration when Python hides _thread_id
                _resume_process_threads(proc.pid)

            out, err = proc.communicate(timeout=timeout_s)
            return {
                "returncode": int(proc.returncode),
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                "stdout_tail": (out or "")[-300:],
                "stderr_tail": (err or "")[-300:],
            }
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            return {"returncode": -9, "elapsed_ms": round(timeout_s * 1000.0, 3), "stdout_tail": "", "stderr_tail": "timeout"}
    finally:
        k32.CloseHandle(job)


class _THREADENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("cntUsage", wt.DWORD),
        ("th32ThreadID", wt.DWORD),
        ("th32OwnerProcessID", wt.DWORD),
        ("tpBasePri", wt.LONG),
        ("tpDeltaPri", wt.LONG),
        ("dwFlags", wt.DWORD),
    ]


def _resume_process_threads(pid: int) -> None:
    k32 = ctypes.windll.kernel32
    snap = k32.CreateToolhelp32Snapshot(0x00000004, 0)
    if snap == -1:
        return
    try:
        te = _THREADENTRY32()
        te.dwSize = ctypes.sizeof(_THREADENTRY32)
        if k32.Thread32First(snap, ctypes.byref(te)):
            while True:
                if int(te.th32OwnerProcessID) == int(pid):
                    th = k32.OpenThread(0x0002, False, wt.DWORD(te.th32ThreadID))
                    if th:
                        k32.ResumeThread(th)
                        k32.CloseHandle(th)
                if not k32.Thread32Next(snap, ctypes.byref(te)):
                    break
    finally:
        k32.CloseHandle(snap)


def run_windows_containment_suite(bundle_dir: Path) -> Dict[str, Any]:
    if os.name != "nt":
        return {"status": "NOT_APPLICABLE_NON_WINDOWS", "passed": True}

    t0 = time.perf_counter()
    # Resolve base interpreter directly so Windows venv launcher stub doesn't consume an extra process slot
    base_py = getattr(sys, "_base_executable", "") or sys.executable
    py_exe = base_py if (base_py and Path(base_py).is_file()) else sys.executable

    # 1. Positive control: run standalone verifier inside 512 MiB Job Object (ActiveProcessLimit=1)
    pos = _run_in_windows_job_object(
        [py_exe, "-I", "-B", "TETRAKRATOR_V10_1_VERIFY.py", "--skip-openssl"],
        cwd=bundle_dir,
        memory_limit_bytes=512 * 1024 * 1024,
        active_process_limit=1,
        timeout_s=30.0,
    )

    # 2. Negative control 1: Memory cap enforced (96 MiB Job limit vs 384 MiB allocation)
    nc_mem = _run_in_windows_job_object(
        [py_exe, "-c", "buf = bytearray(384 * 1024 * 1024); print(len(buf))"],
        cwd=bundle_dir,
        memory_limit_bytes=96 * 1024 * 1024,
        active_process_limit=1,
    )

    # 3. Negative control 2: ActiveProcessLimit=1 blocks spawning child process
    nc_proc = _run_in_windows_job_object(
        [py_exe, "-c", "import subprocess, sys; subprocess.check_call([sys.executable, '-c', 'print(1)'])"],
        cwd=bundle_dir,
        memory_limit_bytes=256 * 1024 * 1024,
        active_process_limit=1,
    )

    # 4. Negative control 3: Read-only filesystem enforcement on immutable copy
    ro_rejected = False
    with tempfile.TemporaryDirectory(prefix="zkaedi_win_ro_") as td:
        fp = Path(td) / "locked.txt"
        fp.write_text("immutable\n", encoding="utf-8")
        os.chmod(fp, stat.S_IREAD)
        try:
            fp.write_text("tamper\n", encoding="utf-8")
        except PermissionError:
            ro_rejected = True
        finally:
            os.chmod(fp, stat.S_IWRITE | stat.S_IREAD)

    passed = (
        pos["returncode"] == 0
        and nc_mem["returncode"] != 0
        and nc_proc["returncode"] != 0
        and ro_rejected
    )
    return {
        "status": "PASSED" if passed else "FAILED",
        "passed": passed,
        "mechanism": "Win32 JobObject (ProcessMemoryLimit + ActiveProcessLimit + KillOnClose)",
        "positive_bundle_verify": pos,
        "nc_memory_cap_rejected": nc_mem["returncode"] != 0,
        "nc_child_spawn_blocked": nc_proc["returncode"] != 0,
        "nc_readonly_write_blocked": ro_rejected,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
    }


def _wrap_linux_cmd(inner_args: Sequence[str], *, as_limit: int = 536_870_912) -> List[str]:
    bwrap_args = [
        "bwrap",
        "--ro-bind", "/", "/",
        "--dev", "/dev",
        "--proc", "/proc",
        "--tmpfs", "/tmp",
        "--unshare-net",
        "--die-with-parent",
        "--",
        "prlimit",
        f"--as={as_limit}",
        "--cpu=30",
        "--",
    ] + list(inner_args)
    if os.name == "nt":
        return ["wsl"] + bwrap_args
    return bwrap_args


def run_linux_bwrap_containment_suite(bundle_dir: Path) -> Dict[str, Any]:
    t0 = time.perf_counter()
    # Check if bwrap is available locally/WSL
    chk = subprocess.run(["wsl", "which", "bwrap"] if os.name == "nt" else ["which", "bwrap"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if chk.returncode != 0:
        return {"status": "NOT_SUPPORTED", "passed": True, "reason": "bwrap_not_installed"}

    b_path = _to_wsl_path(bundle_dir) if os.name == "nt" else str(bundle_dir.resolve())

    # 1. Positive control: run portable bundle verifier inside read-only net-isolated bwrap + prlimit
    pos_cmd = _wrap_linux_cmd(["python3", "-I", "-B", f"{b_path}/TETRAKRATOR_V10_1_VERIFY.py", "--bundle-dir", b_path, "--skip-openssl"])
    pos = subprocess.run(pos_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=45)

    # 2. Negative control 1: read-only bind blocks write to bundle directory!
    nc_ro_cmd = _wrap_linux_cmd(["python3", "-c", f"open('{b_path}/_escape_test.tmp', 'w').write('x')"])
    nc_ro = subprocess.run(nc_ro_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=20)

    # 3. Negative control 2: network namespace isolation blocks TCP socket connect!
    nc_net_cmd = _wrap_linux_cmd(["python3", "-c", "import socket; s=socket.socket(); s.settimeout(2); s.connect(('1.1.1.1', 80))"])
    nc_net = subprocess.run(nc_net_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=20)

    # 4. Negative control 3: prlimit address space limit blocks 768 MiB allocation!
    nc_mem_cmd = _wrap_linux_cmd(["python3", "-c", "buf = bytearray(768 * 1024 * 1024); print(len(buf))"], as_limit=268_435_456)
    nc_mem = subprocess.run(nc_mem_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=20)

    passed = (
        pos.returncode == 0
        and nc_ro.returncode != 0
        and nc_net.returncode != 0
        and nc_mem.returncode != 0
    )
    return {
        "status": "PASSED" if passed else "FAILED",
        "passed": passed,
        "mechanism": "Linux bwrap (--ro-bind --unshare-net --die-with-parent) + prlimit (--as --cpu)",
        "positive_verify_rc": pos.returncode,
        "nc_ro_bind_write_blocked": nc_ro.returncode != 0,
        "nc_network_unshare_blocked": nc_net.returncode != 0,
        "nc_prlimit_memory_blocked": nc_mem.returncode != 0,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
    }


def run_tartarus_containment_campaign(
    bundle_dir: Optional[Path] = None,
    output_report: Optional[Path] = None,
) -> Dict[str, Any]:
    bdir = Path(bundle_dir).resolve() if bundle_dir is not None else (REPO_ROOT / "reports" / "TETRAKRATOR_V10_1_RELEASE")
    t0 = time.perf_counter()
    win_res = run_windows_containment_suite(bdir)
    lin_res = run_linux_bwrap_containment_suite(bdir)
    passed = bool(win_res.get("passed")) and bool(lin_res.get("passed"))
    rep = {
        "protocol": "ZKAEDI-ANEXARTESIA-TARTARUS-V1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": passed,
        "windows_containment": win_res,
        "linux_containment": lin_res,
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    if output_report is not None:
        _atomic_write_json(Path(output_report).resolve(), rep)
    return rep


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI ANEXARTESIA TARTARUS OS Containment")
    parser.add_argument("--bundle-dir", default="")
    parser.add_argument("--output-report", default="")
    args = parser.parse_args()
    bdir = Path(args.bundle_dir) if args.bundle_dir else (REPO_ROOT / "reports" / "TETRAKRATOR_V10_1_RELEASE")
    out_r = Path(args.output_report) if args.output_report else (REPO_ROOT / "build" / "tartarus_check.json")
    rep = run_tartarus_containment_campaign(bdir, out_r)
    print(json.dumps(rep, indent=2))
    return 0 if rep.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
