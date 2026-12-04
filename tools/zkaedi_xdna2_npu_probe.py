#!/usr/bin/env python3
"""Physical AMD XDNA 2 Krackan NPU hardware probe via DXCore + XRT xrt-smi."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import hashlib
import json
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = REPO_ROOT / "reports"
DRIVER_REPO = Path(r"C:\Windows\System32\DriverStore\FileRepository")


def find_xrt_smi() -> Path:
    """Locate xrt-smi.exe inside the newest AMD kipudrv driver store folder."""
    candidates = sorted(DRIVER_REPO.glob("kipudrv.inf_*"), key=lambda p: p.stat().st_mtime, reverse=True)
    for folder in candidates:
        exe = folder / "xrt-smi.exe"
        if exe.exists() and (folder / "gemm_elf_17f0_20.xclbin").exists():
            return exe
    for folder in candidates:
        exe = folder / "xrt-smi.exe"
        if exe.exists():
            return exe
    raise FileNotFoundError("xrt-smi.exe not found in DriverStore kipudrv.inf_*")


def probe_dxcore_npu() -> Optional[Dict[str, Any]]:
    """Query Windows DXCore for physical NPU Compute Accelerator adapters (Rule AV-1)."""
    try:
        dxcore = ctypes.windll.dxcore
    except OSError:
        return None

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD), ("Data4", ctypes.c_ubyte * 8)]

    def make_guid(d1: int, d2: int, d3: int, d4: List[int]) -> GUID:
        return GUID(d1, d2, d3, (ctypes.c_ubyte * 8)(*d4))

    class HWID(ctypes.Structure):
        _fields_ = [("vendorID", wt.UINT), ("deviceID", wt.UINT), ("subSysID", wt.UINT), ("revision", wt.UINT)]

    class LUID(ctypes.Structure):
        _fields_ = [("LowPart", wt.DWORD), ("HighPart", wt.LONG)]

    iid_factory = make_guid(0x78EE5945, 0xC36E, 0x4B13, [0xA6, 0x69, 0x00, 0x5D, 0xD1, 0x1C, 0x0F, 0x06])
    iid_list = make_guid(0x526C7776, 0x40E9, 0x459B, [0xB7, 0x11, 0xF3, 0x2A, 0xD7, 0x6D, 0xFC, 0x28])
    iid_adp = make_guid(0xF0DB4C7F, 0xFE5A, 0x42A2, [0xBD, 0x62, 0xF2, 0xA6, 0xCF, 0x6F, 0xC8, 0x3E])
    attr_npu = make_guid(0xD46140C4, 0xADD7, 0x451B, [0x9E, 0x56, 0x06, 0xFE, 0x8C, 0x3B, 0x58, 0xED])

    factory = ctypes.c_void_p()
    if dxcore.DXCoreCreateAdapterFactory(ctypes.byref(iid_factory), ctypes.byref(factory)) != 0:
        return None

    vtbl = ctypes.cast(ctypes.cast(factory, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    create_list = ctypes.WINFUNCTYPE(
        ctypes.c_long, ctypes.c_void_p, wt.UINT, ctypes.POINTER(GUID), ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)
    )(vtbl[3])
    release_factory = ctypes.WINFUNCTYPE(wt.ULONG, ctypes.c_void_p)(vtbl[2])

    alist = ctypes.c_void_p()
    if create_list(factory, 1, ctypes.byref(attr_npu), ctypes.byref(iid_list), ctypes.byref(alist)) != 0:
        release_factory(factory)
        return None

    lvtbl = ctypes.cast(ctypes.cast(alist, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    get_adapter = ctypes.WINFUNCTYPE(
        ctypes.c_long, ctypes.c_void_p, wt.UINT, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)
    )(lvtbl[3])
    get_count = ctypes.WINFUNCTYPE(wt.UINT, ctypes.c_void_p)(lvtbl[4])
    release_list = ctypes.WINFUNCTYPE(wt.ULONG, ctypes.c_void_p)(lvtbl[2])

    cnt = int(get_count(alist))
    result: Optional[Dict[str, Any]] = None
    if cnt > 0:
        adp = ctypes.c_void_p()
        if get_adapter(alist, 0, ctypes.byref(iid_adp), ctypes.byref(adp)) == 0:
            avtbl = ctypes.cast(ctypes.cast(adp, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
            get_prop = ctypes.WINFUNCTYPE(
                ctypes.c_long, ctypes.c_void_p, wt.UINT, ctypes.c_size_t, ctypes.c_void_p
            )(avtbl[6])
            release_adp = ctypes.WINFUNCTYPE(wt.ULONG, ctypes.c_void_p)(avtbl[2])
            buf = ctypes.create_string_buffer(256)
            get_prop(adp, 2, 256, buf)
            hw = HWID()
            get_prop(adp, 3, ctypes.sizeof(hw), ctypes.byref(hw))
            luid = LUID()
            get_prop(adp, 0, ctypes.sizeof(luid), ctypes.byref(luid))
            is_hw = ctypes.c_bool()
            get_prop(adp, 11, ctypes.sizeof(is_hw), ctypes.byref(is_hw))
            result = {
                "adapter_count": cnt,
                "description": buf.value.decode("utf-8", "replace"),
                "vendor_id": f"0x{hw.vendorID:04x}",
                "device_id": f"0x{hw.deviceID:04x}",
                "is_hardware": bool(is_hw.value),
                "luid": f"{luid.HighPart}:{luid.LowPart}",
            }
            release_adp(adp)

    release_list(alist)
    release_factory(factory)
    return result


def _run_xrt_json(xrt_smi: Path, subargs: List[str], timeout: int = 60) -> Dict[str, Any]:
    with tempfile.TemporaryDirectory() as td:
        out_json = Path(td) / "xrt_out.json"
        cmd = [str(xrt_smi), *subargs, "-f", "JSON", "-o", str(out_json), "--batch"]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout)
        if proc.returncode != 0 or not out_json.exists():
            raise RuntimeError(f"xrt-smi {' '.join(subargs)} failed (rc={proc.returncode}): {proc.stdout}\n{proc.stderr}")
        return json.loads(out_json.read_text(encoding="utf-8"))


def run_xdna2_probe(out_path: Path | None = None) -> Dict[str, Any]:
    """Execute live DXCore + XRT examine + XRT validate (gemm, latency, throughput) on AMD XDNA 2 NPU."""
    xrt_smi = find_xrt_smi()
    dxcore_info = probe_dxcore_npu()
    examine = _run_xrt_json(xrt_smi, ["examine"])

    host = examine.get("system", {}).get("host", {})
    xrt_meta = host.get("xrt", {})
    devices = host.get("devices", [])
    if not devices:
        raise RuntimeError("No XRT devices reported by xrt-smi examine")
    dev0 = devices[0]
    bdf = dev0["bdf"]

    validate = _run_xrt_json(xrt_smi, ["validate", "-d", bdf, "-r", "gemm", "-r", "latency", "-r", "throughput"])
    logical = validate.get("logical_devices", [{}])[0]
    raw_tests = logical.get("tests", [])

    parsed_tests: Dict[str, Dict[str, Any]] = {}
    for t in raw_tests:
        name = t.get("name", "unknown")
        details = "; ".join(
            str(entry.get("Details", "")).strip()
            for entry in t.get("log", [])
            if isinstance(entry, dict) and entry.get("Details")
        )
        parsed_tests[name] = {
            "status": t.get("status", "UNKNOWN"),
            "description": t.get("description", ""),
            "details": details,
        }

    passed_any = any(v.get("status") == "PASSED" for v in parsed_tests.values())
    all_passed = bool(parsed_tests) and all(v.get("status") == "PASSED" for v in parsed_tests.values())
    ok = bool(dxcore_info and dxcore_info.get("is_hardware") and dev0.get("is_ready") == "true" and passed_any)

    receipt: Dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "xrt_smi_path": str(xrt_smi),
        "dxcore_adapter": dxcore_info,
        "xrt": {
            "version": xrt_meta.get("version"),
            "drivers": xrt_meta.get("drivers", []),
        },
        "device": {
            "bdf": bdf,
            "name": dev0.get("name"),
            "device_class": dev0.get("device_class"),
            "firmware_version": dev0.get("firmware_version"),
            "is_ready": dev0.get("is_ready"),
            "power_mode": logical.get("power_mode"),
        },
        "validate_tests": parsed_tests,
        "all_validate_passed": all_passed,
        "directml_interop_note": (
            "D3D12CreateDevice on the DXCore NPU adapter returns DXGI_ERROR_UNSUPPORTED (0x887a0004); "
            "AMD XDNA 2 Krackan executes native AIE2P xclbin/elf kernels via XRT (xrt-smi / VitisAI), "
            "while DirectML device_id=1 targets AMD Radeon(TM) Graphics."
        ),
        "status": "PASS" if ok else "FAIL",
    }
    digest = hashlib.sha256(json.dumps(receipt, sort_keys=True).encode("utf-8")).hexdigest()
    receipt["sha256"] = digest

    target = out_path or (REPORTS_DIR / "XDNA2_NPU_HARDWARE_RECEIPT.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


def main() -> int:
    receipt = run_xdna2_probe()
    dev = receipt["device"]
    print("=" * 72)
    print(f"AMD XDNA 2 NPU HARDWARE PROBE: [{dev['bdf']}] {dev['name']} (FW {dev['firmware_version']})")
    print("=" * 72)
    if receipt["dxcore_adapter"]:
        da = receipt["dxcore_adapter"]
        print(f"  DXCore : {da['description']} | Vendor={da['vendor_id']} Dev={da['device_id']} LUID={da['luid']}")
    for name, info in receipt["validate_tests"].items():
        print(f"  Test {name:<11}: {info['status']} | {info['details']}")
    print(f"  Status : {receipt['status']} | SHA256={receipt['sha256'][:24]}...")
    print(f"  Receipt: {REPORTS_DIR / 'XDNA2_NPU_HARDWARE_RECEIPT.json'}")
    return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
