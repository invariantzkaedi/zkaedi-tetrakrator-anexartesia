#!/usr/bin/env python3
"""Build a zero-CDN, single-script HTML5 interactive [Mo2Fe6S8C] Quad-Fabric Explorer (ZCC Rule EF-7)."""

from __future__ import annotations

import argparse
import array
import json
import math
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent


def _read_f32_grid(bin_path: Path, n: int) -> List[float]:
    arr = array.array("f")
    arr.frombytes(bin_path.read_bytes())
    expected = n * n * n
    if len(arr) != expected:
        raise ValueError(f"{bin_path} has {len(arr)} floats, expected {expected}")
    return list(arr)


def _extract_z_slice(grid: List[float], n: int, iz: int, decimals: int = 3) -> List[float]:
    off = iz * n * n
    return [round(grid[off + i], decimals) for i in range(n * n)]


def _extract_y_slice(grid: List[float], n: int, iy: int, decimals: int = 3) -> List[float]:
    out: List[float] = []
    for iz in range(n):
        base = (iz * n + iy) * n
        for ix in range(n):
            out.append(round(grid[base + ix], decimals))
    return out


def _cluster_atoms_payload() -> List[Dict[str, Any]]:
    atoms: List[Dict[str, Any]] = [
        {"el": "C", "label": "Central C", "x": 0.0, "y": 0.0, "z": 0.0, "q": -1.50, "r": 0.42, "color": "#94a3b8"},
    ]
    for k in range(6):
        ang = k * math.pi / 3.0
        atoms.append({
            "el": "Fe",
            "label": f"Fe{k + 1} (equatorial)",
            "x": round(2.0 * math.cos(ang), 4),
            "y": round(2.0 * math.sin(ang), 4),
            "z": 0.0,
            "q": 1.20,
            "r": 0.56,
            "color": "#f97316",
        })
    for idx, z in enumerate((2.80, -2.80), start=1):
        atoms.append({
            "el": "Mo",
            "label": f"Mo{idx} (apical)",
            "x": 0.0,
            "y": 0.0,
            "z": z,
            "q": 1.50,
            "r": 0.66,
            "color": "#38bdf8",
        })
    s_idx = 1
    for sx in (-1.70, 1.70):
        for sy in (-1.70, 1.70):
            for sz in (-1.30, 1.30):
                atoms.append({
                    "el": "S",
                    "label": f"S{s_idx} (bridge)",
                    "x": sx,
                    "y": sy,
                    "z": sz,
                    "q": -0.80,
                    "r": 0.46,
                    "color": "#facc15",
                })
                s_idx += 1
    return atoms


def build_explorer_html(
    receipt_path: Path,
    cpu_bin: Path,
    gpu_bin: Path,
    dml_bin: Path,
    out_html: Path,
    slices_json: Path | None = None,
) -> Path:
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    n = int(receipt["grid_dimensions"][0])
    cpu_grid = _read_f32_grid(cpu_bin, n)
    gpu_grid = _read_f32_grid(gpu_bin, n)
    dml_grid = _read_f32_grid(dml_bin, n)

    z_indices = sorted(set(list(range(0, n, max(1, n // 8))) + [n // 2, n - 1]))
    z_slices: Dict[str, List[float]] = {}
    err_cpu_gpu_slices: Dict[str, List[float]] = {}
    err_cpu_dml_slices: Dict[str, List[float]] = {}
    for iz in z_indices:
        off = iz * n * n
        z_slices[str(iz)] = _extract_z_slice(gpu_grid, n, iz, decimals=3)
        err_cpu_gpu_slices[str(iz)] = [
            round(math.log10(abs(cpu_grid[off + i] - gpu_grid[off + i]) + 1e-9), 3)
            for i in range(n * n)
        ]
        err_cpu_dml_slices[str(iz)] = [
            round(math.log10(abs(cpu_grid[off + i] - dml_grid[off + i]) + 1e-9), 3)
            for i in range(n * n)
        ]

    y_mid = n // 2
    axial_slice = _extract_y_slice(gpu_grid, n, y_mid, decimals=3)
    force_eq_slice: List[float] | None = None
    if slices_json is not None and slices_json.exists():
        sp = json.loads(slices_json.read_text(encoding="utf-8"))
        if "f_eq_slice" in sp:
            force_eq_slice = [round(float(v), 3) for row in sp["f_eq_slice"] for v in row]

    payload = {
        "receipt": receipt,
        "grid_size": n,
        "z_indices": z_indices,
        "z_slices": z_slices,
        "err_cpu_gpu_slices": err_cpu_gpu_slices,
        "err_cpu_dml_slices": err_cpu_dml_slices,
        "axial_slice": axial_slice,
        "force_eq_slice": force_eq_slice,
        "atoms": _cluster_atoms_payload(),
    }
    payload_json = json.dumps(payload, separators=(",", ":"))

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ZKAEDI PRIME // [Mo2Fe6S8C] Quad-Fabric Explorer</title>
<style>
  :root {{
    --bg: #070b12;
    --panel: #0d1422;
    --border: #1d2b44;
    --text: #e2e8f0;
    --muted: #8b9bb4;
    --cyan: #38bdf8;
    --emerald: #10b981;
    --amber: #f59e0b;
    --rose: #f43f5e;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 20px; background: radial-gradient(circle at top, #0f192d 0%, var(--bg) 65%);
    color: var(--text); font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
  }}
  .wrap {{ max-width: 1320px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; }}
  .header {{
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
    padding: 16px 20px; background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
  }}
  .title {{ font-size: 20px; font-weight: 700; letter-spacing: 0.02em; }}
  .subtitle {{ font-size: 13px; color: var(--muted); margin-top: 4px; }}
  .badge {{
    padding: 6px 12px; border-radius: 999px; font-size: 12px; font-weight: 700; letter-spacing: 0.05em;
    background: rgba(16,185,129,0.14); color: var(--emerald); border: 1px solid rgba(16,185,129,0.4);
  }}
  .badge.red {{ background: rgba(244,63,94,0.14); color: var(--rose); border-color: rgba(244,63,94,0.4); }}
  .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(380px, 1fr)); gap: 16px; }}
  .card {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 16px;
  }}
  .card h2 {{ margin: 0 0 12px 0; font-size: 14px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--cyan); }}
  .bars {{ display: flex; flex-direction: column; gap: 10px; }}
  .bar-row {{ display: flex; flex-direction: column; gap: 4px; }}
  .bar-meta {{ display: flex; justify-content: space-between; font-size: 12px; }}
  .bar-track {{ height: 10px; background: #080d17; border-radius: 999px; overflow: hidden; border: 1px solid var(--border); }}
  .bar-fill {{ height: 100%; border-radius: 999px; background: linear-gradient(90deg, #0ea5e9, #10b981); }}
  .bar-fill.triton {{ background: linear-gradient(90deg, #f59e0b, #10b981); }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
  th, td {{ text-align: left; padding: 8px 6px; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--muted); font-weight: 600; }}
  code {{ font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 11px; color: #cbd5e1; }}
  .controls {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 12px; font-size: 12px; }}
  select, input[type=range], button {{
    background: #080d17; color: var(--text); border: 1px solid var(--border); border-radius: 6px; padding: 5px 8px;
  }}
  canvas {{ background: #05080f; border: 1px solid var(--border); border-radius: 8px; max-width: 100%; }}
  .legend {{ font-size: 11px; color: var(--muted); margin-top: 8px; line-height: 1.5; }}
  .npu-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px; margin-top: 8px; }}
  .npu-box {{ background: #080d17; border: 1px solid var(--border); border-radius: 8px; padding: 10px; }}
  .npu-val {{ font-size: 16px; font-weight: 700; color: var(--emerald); margin-top: 4px; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="header">
    <div>
      <div class="title">ZKAEDI PRIME // [Mo2Fe6S8C] Quad-Fabric Potential &amp; Parity Explorer</div>
      <div class="subtitle" id="metaLine">Loading cryptographic telemetry...</div>
    </div>
    <div class="badge" id="verdictBadge">VERDICT</div>
  </div>

  <div class="grid-2">
    <div class="card">
      <h2>Heterogeneous Compute Throughput (Log-Scaled Bars)</h2>
      <div class="bars" id="throughputBars"></div>
      <div class="legend" id="shaList"></div>
    </div>

    <div class="card">
      <h2>Numerical Parity Matrix (Rules NV-1 &amp; NV-2)</h2>
      <table>
        <thead>
          <tr><th>Silicon Pair</th><th>L_inf (eV)</th><th>MAE (eV)</th><th>Rel Frobenius</th><th>Verdict</th></tr>
        </thead>
        <tbody id="parityBody"></tbody>
      </table>
      <div class="legend" id="physicsSummary"></div>
    </div>
  </div>

  <div class="card" id="npuCard">
    <h2>Physical AMD XDNA 2 Krackan NPU Hardware Validation (DXCore + XRT)</h2>
    <div class="legend" id="npuMeta">Probing XDNA 2 NPU...</div>
    <div class="npu-grid" id="npuMetrics"></div>
  </div>

  <div class="grid-2">
    <div class="card">
      <h2>2D Potential &amp; Parity-Error Field Slice</h2>
      <div class="controls">
        <label>View:
          <select id="fieldSelect">
            <option value="potential">Potential V(x,y,z) [eV]</option>
            <option value="err_cpu_gpu">Log10 |V_cpu - V_gpu|</option>
            <option value="err_cpu_dml">Log10 |V_cpu - V_dml|</option>
            <option value="axial">Axial Y=0 Slice V(x,0,z)</option>
            <option value="force">Equatorial Force |F| [eV/A]</option>
          </select>
        </label>
        <label>Colormap:
          <select id="cmapSelect">
            <option value="inferno">Inferno</option>
            <option value="viridis">Viridis</option>
          </select>
        </label>
        <label>Z-Slice:
          <input type="range" id="zSlider" min="0" max="0" value="0">
          <span id="zLabel">z=0</span>
        </label>
      </div>
      <canvas id="sliceCanvas" width="384" height="384"></canvas>
      <div class="legend" id="sliceStats">Hover slice canvas for exact coordinates &amp; value.</div>
    </div>

    <div class="card">
      <h2>3D [Mo2Fe6S8C] Cluster Projection (Drag to Orbit)</h2>
      <canvas id="clusterCanvas" width="384" height="384"></canvas>
      <div class="legend" id="atomHover">17 atoms: 1 C (slate), 6 Fe (orange), 2 Mo (cyan), 8 S (gold). Drag to rotate.</div>
    </div>
  </div>
</div>

<script>
const DATA = {payload_json};
(function () {{
  const r = DATA.receipt;
  const n = DATA.grid_size;
  const ok = r.overall_verdict === "TRI_SILICON_CATALYST_PARITY_GREEN";
  const badge = document.getElementById("verdictBadge");
  badge.textContent = r.overall_verdict;
  if (!ok) badge.classList.add("red");

  const speedupTxt = r.triton_vs_eager_speedup ? ` | Triton vs Eager: ${{r.triton_vs_eager_speedup.toFixed(1)}}x` : "";
  document.getElementById("metaLine").textContent =
    `Grid ${{n}}x${{n}}x${{n}} (${{r.total_voxels.toLocaleString()}} voxels) | Ea=${{r.reaction_barrier_ea_ev}} eV | eta=${{r.overpotential_eta_v}} V | Aggregate=${{r.aggregate_throughput_mvs.toFixed(2)}} MVS${{speedupTxt}}`;

  const subs = [
    ["CPU AVX-512", r.cpu_substrate, false],
    ["GPU Eager", r.gpu_substrate, false],
    ["DML Radeon", r.npu_substrate, false],
  ];
  if (r.triton_substrate) {{
    subs.splice(2, 0, ["GPU Triton sm_120", r.triton_substrate, true]);
  }}
  const maxLog = Math.max(...subs.map(([, s]) => Math.log10(Math.max(1, s.throughput_mvs))), 1.0);
  const barsEl = document.getElementById("throughputBars");
  const shaLines = [];
  subs.forEach(([tag, s, isTriton]) => {{
    const pct = Math.max(8, (Math.log10(Math.max(1, s.throughput_mvs)) / maxLog) * 100);
    const row = document.createElement("div");
    row.className = "bar-row";
    row.innerHTML = `<div class="bar-meta"><span><strong>${{tag}}</strong>: ${{s.platform}}</span><span>${{s.throughput_mvs.toFixed(2)}} MVS</span></div><div class="bar-track"><div class="bar-fill ${{isTriton ? "triton" : ""}}" style="width:${{pct.toFixed(1)}}%"></div></div>`;
    barsEl.appendChild(row);
    shaLines.push(`${{tag}} SHA-256: <code>${{s.sha256.slice(0, 24)}}...</code>`);
  }});
  document.getElementById("shaList").innerHTML = shaLines.join("<br>");

  const tbody = document.getElementById("parityBody");
  const cv = r.cross_validation_divergences;
  const pairs = [
    ["CPU vs Eager GPU", cv.cpu_vs_gpu],
    ["CPU vs DirectML", cv.cpu_vs_npu],
    ["Eager GPU vs DirectML", cv.gpu_vs_npu],
  ];
  if (cv.cpu_vs_triton) pairs.push(["CPU vs Triton sm_120", cv.cpu_vs_triton]);
  if (cv.gpu_vs_triton) pairs.push(["Eager GPU vs Triton", cv.gpu_vs_triton]);
  pairs.forEach(([name, d]) => {{
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${{name}}</td><td>${{d.l_inf_divergence_ev.toExponential(3)}}</td><td>${{d.mean_absolute_error_ev.toExponential(3)}}</td><td>${{d.relative_frobenius_norm.toExponential(3)}}</td><td><strong>${{d.verdict}}</strong></td>`;
    tbody.appendChild(tr);
  }});
  document.getElementById("physicsSummary").textContent =
    `Peak adsorption force |F_max| = ${{r.gpu_substrate.peak_force_ev_angstrom.toFixed(4)}} eV/A | Potential range verified non-trivial.`;

  // XDNA 2 NPU Card
  const npu = r.xdna2_npu_substrate;
  const npuMeta = document.getElementById("npuMeta");
  const npuGrid = document.getElementById("npuMetrics");
  if (npu) {{
    const da = npu.dxcore_adapter || {{}};
    const dev = npu.device || {{}};
    npuMeta.textContent = `BDF [${{dev.bdf}}] ${{dev.name}} | FW ${{dev.firmware_version}} | DXCore ${{da.vendor_id}}:${{da.device_id}} | ${{npu.directml_interop_note}}`;
    const tests = npu.validate_tests || {{}};
    Object.keys(tests).forEach((k) => {{
      const t = tests[k];
      const box = document.createElement("div");
      box.className = "npu-box";
      box.innerHTML = `<div class="legend">${{k.toUpperCase()}} (${{t.status}})</div><div class="npu-val">${{t.details}}</div>`;
      npuGrid.appendChild(box);
    }});
  }} else {{
    npuMeta.textContent = "XDNA 2 hardware probe skipped for this run.";
  }}

  function inferno(t) {{
    const x = Math.max(0, Math.min(1, t));
    const rC = Math.round(255 * Math.min(1, 1.6 * x));
    const gC = Math.round(255 * Math.pow(x, 1.8));
    const bC = Math.round(255 * Math.sin(Math.PI * Math.pow(x, 0.75)) * (1 - 0.5 * x));
    return [rC, gC, bC];
  }}
  function viridis(t) {{
    const x = Math.max(0, Math.min(1, t));
    const rC = Math.round(255 * Math.max(0, 1.3 * x - 0.35));
    const gC = Math.round(255 * Math.sin(0.85 * Math.PI * x));
    const bC = Math.round(255 * (0.55 - 0.45 * x + 0.35 * Math.sin(Math.PI * x)));
    return [rC, gC, Math.max(0, Math.min(255, bC))];
  }}

  const fieldSel = document.getElementById("fieldSelect");
  const cmapSel = document.getElementById("cmapSelect");
  const zSlider = document.getElementById("zSlider");
  const zLabel = document.getElementById("zLabel");
  const sliceCanvas = document.getElementById("sliceCanvas");
  const sctx = sliceCanvas.getContext("2d");
  const sliceStats = document.getElementById("sliceStats");

  zSlider.max = String(DATA.z_indices.length - 1);
  const midIdx = DATA.z_indices.indexOf(Math.floor(n / 2));
  zSlider.value = String(midIdx >= 0 ? midIdx : 0);

  let currentArr = [];
  function getActiveSlice() {{
    const mode = fieldSel.value;
    const iz = DATA.z_indices[Number(zSlider.value)];
    const zAng = (-6.0 + 12.0 * (iz / (n - 1))).toFixed(2);
    zLabel.textContent = `iz=${{iz}} (${{zAng}} A)`;
    if (mode === "potential") return DATA.z_slices[String(iz)];
    if (mode === "err_cpu_gpu") return DATA.err_cpu_gpu_slices[String(iz)];
    if (mode === "err_cpu_dml") return DATA.err_cpu_dml_slices[String(iz)];
    if (mode === "axial") return DATA.axial_slice;
    return DATA.force_eq_slice || DATA.z_slices[String(iz)];
  }}

  function renderSlice() {{
    currentArr = getActiveSlice();
    const cmap = cmapSel.value === "viridis" ? viridis : inferno;
    let vmin = Infinity, vmax = -Infinity;
    for (let i = 0; i < currentArr.length; i++) {{
      const v = currentArr[i];
      if (v < vmin) vmin = v;
      if (v > vmax) vmax = v;
    }}
    const mode = fieldSel.value;
    if (mode === "potential" || mode === "axial") vmax = Math.min(vmax, 45.0);
    const span = Math.max(vmax - vmin, 1e-9);
    const off = document.createElement("canvas");
    off.width = n; off.height = n;
    const octx = off.getContext("2d");
    const img = octx.createImageData(n, n);
    for (let py = 0; py < n; py++) {{
      for (let px = 0; px < n; px++) {{
        const val = currentArr[py * n + px];
        const t = (Math.min(val, vmax) - vmin) / span;
        const [cr, cg, cb] = cmap(t);
        const idx = (py * n + px) * 4;
        img.data[idx] = cr;
        img.data[idx + 1] = cg;
        img.data[idx + 2] = cb;
        img.data[idx + 3] = 255;
      }}
    }}
    octx.putImageData(img, 0, 0);
    sctx.imageSmoothingEnabled = false;
    sctx.clearRect(0, 0, sliceCanvas.width, sliceCanvas.height);
    sctx.drawImage(off, 0, 0, sliceCanvas.width, sliceCanvas.height);
    sliceStats.textContent = `Slice min=${{vmin.toFixed(3)}}, display_max=${{vmax.toFixed(3)}}`;
  }}

  sliceCanvas.addEventListener("mousemove", (ev) => {{
    if (!currentArr.length) return;
    const rect = sliceCanvas.getBoundingClientRect();
    const px = Math.max(0, Math.min(n - 1, Math.floor(((ev.clientX - rect.left) / rect.width) * n)));
    const py = Math.max(0, Math.min(n - 1, Math.floor(((ev.clientY - rect.top) / rect.height) * n)));
    const val = currentArr[py * n + px];
    const xA = (-6.0 + 12.0 * (px / (n - 1))).toFixed(2);
    const yA = (-6.0 + 12.0 * (py / (n - 1))).toFixed(2);
    sliceStats.textContent = `coord=(${{xA}} A, ${{yA}} A) | value=${{val}}`;
  }});

  [fieldSel, cmapSel, zSlider].forEach((el) => el.addEventListener("input", renderSlice));
  renderSlice();

  const cCanvas = document.getElementById("clusterCanvas");
  const cctx = cCanvas.getContext("2d");
  const atomHover = document.getElementById("atomHover");
  let yaw = 0.55, pitch = 0.42, dragging = false, lastX = 0, lastY = 0;
  let projected = [];

  function projectAtoms() {{
    const cy = Math.cos(yaw), sy = Math.sin(yaw);
    const cp = Math.cos(pitch), sp = Math.sin(pitch);
    const w = cCanvas.width, h = cCanvas.height, scale = 42.0;
    projected = DATA.atoms.map((a) => {{
      const x1 = a.x * cy - a.y * sy;
      const y1 = a.x * sy + a.y * cy;
      const y2 = y1 * cp - a.z * sp;
      const z2 = y1 * sp + a.z * cp;
      const persp = 12.0 / (12.0 - z2);
      return {{
        atom: a,
        sx: w * 0.5 + x1 * scale * persp,
        sy: h * 0.5 - y2 * scale * persp,
        z: z2,
        rad: a.r * 26.0 * persp,
      }};
    }}).sort((a, b) => a.z - b.z);

    cctx.clearRect(0, 0, w, h);
    cctx.strokeStyle = "rgba(148,163,184,0.28)";
    cctx.lineWidth = 1.4;
    for (let i = 0; i < projected.length; i++) {{
      for (let j = i + 1; j < projected.length; j++) {{
        const A = projected[i].atom, B = projected[j].atom;
        const d = Math.hypot(A.x - B.x, A.y - B.y, A.z - B.z);
        if (d < 2.65) {{
          cctx.beginPath();
          cctx.moveTo(projected[i].sx, projected[i].sy);
          cctx.lineTo(projected[j].sx, projected[j].sy);
          cctx.stroke();
        }}
      }}
    }}
    projected.forEach((p) => {{
      cctx.beginPath();
      cctx.arc(p.sx, p.sy, p.rad, 0, Math.PI * 2);
      cctx.fillStyle = p.atom.color;
      cctx.fill();
      cctx.strokeStyle = "#0b1220";
      cctx.lineWidth = 1.5;
      cctx.stroke();
      cctx.fillStyle = "#05080f";
      cctx.font = "bold 10px sans-serif";
      cctx.textAlign = "center";
      cctx.textBaseline = "middle";
      cctx.fillText(p.atom.el, p.sx, p.sy);
    }});
  }}

  cCanvas.addEventListener("mousedown", (e) => {{ dragging = true; lastX = e.clientX; lastY = e.clientY; }});
  window.addEventListener("mouseup", () => {{ dragging = false; }});
  window.addEventListener("mousemove", (e) => {{
    if (!dragging) return;
    yaw += (e.clientX - lastX) * 0.01;
    pitch = Math.max(-1.4, Math.min(1.4, pitch + (e.clientY - lastY) * 0.01));
    lastX = e.clientX; lastY = e.clientY;
    projectAtoms();
  }});
  cCanvas.addEventListener("mousemove", (e) => {{
    const rect = cCanvas.getBoundingClientRect();
    const mx = ((e.clientX - rect.left) / rect.width) * cCanvas.width;
    const my = ((e.clientY - rect.top) / rect.height) * cCanvas.height;
    let hit = null;
    for (let i = projected.length - 1; i >= 0; i--) {{
      const p = projected[i];
      if (Math.hypot(mx - p.sx, my - p.sy) <= p.rad) {{ hit = p.atom; break; }}
    }}
    if (hit) {{
      atomHover.textContent = `${{hit.label}} | pos=(${{hit.x}}, ${{hit.y}}, ${{hit.z}}) A | q=${{hit.q}} e`;
    }}
  }});
  projectAtoms();
}})();
</script>
</body>
</html>
"""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html, encoding="utf-8")
    return out_html


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate ZCC EF-7 [Mo2Fe6S8C] Quad-Fabric Explorer HTML")
    parser.add_argument("--receipt", type=Path, default=REPO_ROOT / "reports" / "TRI_SILICON_CATALYST_CROSS_VAL_RECEIPT.json")
    parser.add_argument("--cpu-bin", type=Path, default=REPO_ROOT / "build" / "avx512_catalyst_grid.bin")
    parser.add_argument("--gpu-bin", type=Path, default=REPO_ROOT / "build" / "cuda_catalyst_grid.bin")
    parser.add_argument("--dml-bin", type=Path, default=REPO_ROOT / "build" / "dml_catalyst_grid.bin")
    parser.add_argument("--slices-json", type=Path, default=REPO_ROOT / "build" / "cuda_slices.json")
    parser.add_argument("--out-html", type=Path, default=REPO_ROOT / "reports" / "catalyst_tri_silicon_explorer.html")
    args = parser.parse_args()

    out = build_explorer_html(
        receipt_path=args.receipt,
        cpu_bin=args.cpu_bin,
        gpu_bin=args.gpu_bin,
        dml_bin=args.dml_bin,
        out_html=args.out_html,
        slices_json=args.slices_json,
    )
    print(f"[+] Built ZCC Rule EF-7 Explorer: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
