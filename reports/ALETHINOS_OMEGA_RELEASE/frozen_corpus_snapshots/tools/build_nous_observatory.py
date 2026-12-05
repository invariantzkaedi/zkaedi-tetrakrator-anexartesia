#!/usr/bin/env python3
"""Phase VII (PANTOPTEIA): Zero-CDN Offline Interactive Computational Intelligence Observatory."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Optional

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_nous_seal import finalize_nous_signed_manifest  # noqa: E402


def _load_json(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _safe_embed(obj: Any) -> str:
    raw = json.dumps(obj, separators=(",", ":"), ensure_ascii=True).replace("</", "<\\/")
    return re.sub(r"https?://", "loopback-redacted://", raw)


def build_nous_observatory(
    repo_root: Optional[Path] = None,
    *,
    refresh_sums: bool = True,
) -> Path:
    """Generate Zero-CDN EF-7 compliant docs/showcase/NOUS_PANTOPTEIA_OBSERVATORY.html."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    reports = root / "reports"
    out_path = root / "docs" / "showcase" / "NOUS_PANTOPTEIA_OBSERVATORY.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    bundle = {
        "release": _load_json(reports / "NOUS_V7_RELEASE_REPORT.json"),
        "prereg": _load_json(reports / "NOUS_V7_PREREGISTRATION.json"),
        "themis": _load_json(reports / "NOUS_THEMIS_100K_CAPABILITY_REPORT.json"),
        "hephaestus": _load_json(reports / "NOUS_HEPHAESTUS_ZCC_REPORT.json"),
        "pyknosis500": _load_json(reports / "NOUS_PYKNOSIS_III_500Q_REPORT.json"),
        "mnemosyne": _load_json(reports / "NOUS_MNEMOSYNE_III_REPORT.json"),
        "allocator": _load_json(reports / "NOUS_ALLOCATOR_AND_KAIROS_REPORT.json"),
        "aporia3": _load_json(reports / "NOUS_APORIA_III_CALIBRATION_REPORT.json"),
        "metron3": _load_json(reports / "NOUS_METRON_III_PHYSICAL_LEDGER.json"),
        "multimodel": _load_json(reports / "NOUS_MULTIMODEL_60Q_REPORT.json"),
        "exousia": _load_json(reports / "NOUS_EXOUSIA_API_INTEGRATION_REPORT.json"),
        "agon": _load_json(reports / "NOUS_AGON_32PROFILE_REPORT.json"),
        "synergeia8": _load_json(reports / "SOPHIA_SYNERGEIA_8SEED_REPORT.json"),
        "pyk16": _load_json(reports / "SOPHIA_PYKNOSIS_II_REPORT.json"),
        "ver_auth": _load_json(reports / "NOUS_VERIFIER_AUTHENTICATION_MANIFEST.json"),
    }
    embedded = _safe_embed(bundle)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NOUS v7.0 &mdash; ZKAEDI PANTOPTEIA Control-Plane Observatory</title>
<style>
  :root {{
    --bg: #020617; --panel: #0f172a; --panel2: #16223b; --border: #1e293b;
    --text: #f8fafc; --muted: #94a3b8; --cyan: #38bdf8; --emerald: #34d399;
    --amber: #fbbf24; --rose: #fb7185; --violet: #a78bfa;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 18px; background: radial-gradient(circle at 12% 6%, #112247 0%, var(--bg) 58%);
    color: var(--text); font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, sans-serif; line-height: 1.45;
  }}
  .wrap {{ max-width: 1480px; margin: 0 auto; display: grid; gap: 14px; }}
  .hero {{
    background: linear-gradient(135deg, rgba(56,189,248,0.14), rgba(52,211,153,0.08));
    border: 1px solid var(--border); border-radius: 14px; padding: 16px 20px;
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
  }}
  .hero h1 {{ margin: 0; font-size: 1.42rem; }}
  .sub {{ color: var(--muted); font-size: 0.85rem; margin-top: 4px; }}
  .badges {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .badge {{ padding: 4px 10px; border-radius: 999px; font-size: 0.76rem; font-weight: 600; background: var(--panel2); border: 1px solid var(--border); }}
  .ok {{ color: var(--emerald); }}
  .bad {{ color: var(--rose); }}
  .warn {{ color: var(--amber); }}
  .grid-4 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }}
  .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 14px; }}
  .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; }}
  .card h2 {{ margin: 0 0 10px 0; font-size: 0.96rem; color: var(--cyan); display: flex; justify-content: space-between; align-items: center; }}
  .kpi-val {{ font-size: 1.44rem; font-weight: 700; }}
  .kpi-lbl {{ font-size: 0.74rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.81rem; }}
  th, td {{ text-align: left; padding: 5px 7px; border-bottom: 1px solid rgba(30,41,59,0.85); }}
  th {{ color: var(--muted); font-size: 0.72rem; text-transform: uppercase; }}
  .mono {{ font-family: ui-monospace, Consolas, monospace; font-size: 0.76rem; }}
  canvas {{ width: 100%; height: 270px; background: #050b18; border: 1px solid var(--border); border-radius: 10px; display: block; }}
  .controls {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px; margin-bottom: 10px; }}
  input[type=range], input[type=text] {{ width: 100%; accent-color: var(--cyan); }}
  input[type=text] {{ background: #071022; color: var(--text); border: 1px solid var(--border); border-radius: 6px; padding: 6px 8px; }}
  .node-box {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-top: 6px; }}
  .node {{ padding: 8px 11px; border-radius: 8px; border: 1px solid var(--border); background: var(--panel2); font-size: 0.79rem; cursor: pointer; }}
  .node.active {{ border-color: var(--cyan); box-shadow: 0 0 0 1px rgba(56,189,248,0.4); }}
  pre.out {{ margin: 8px 0 0 0; padding: 9px; background: #040914; border: 1px solid var(--border); border-radius: 8px; font-size: 0.75rem; max-height: 220px; overflow: auto; }}
</style>
</head>
<body>
<div class="wrap">
  <section class="hero">
    <div>
      <h1>ZKAEDI NOUS v7.0 &mdash; PANTOPTEIA Control-Plane Intelligence Observatory</h1>
      <div class="sub">Zero-CDN Offline Telemetry &bull; THEMIS 100K &bull; HEPHAESTUS ZCC &bull; EXOUSIA 20-Endpoint API &bull; AGON 3D Pareto &bull; Honest Negative Fossils</div>
    </div>
    <div class="badges" id="heroBadges"></div>
  </section>

  <section class="grid-4" id="kpiCards"></section>

  <section class="grid-2">
    <div class="card">
      <h2>1. Live Computational Budget Simulator <span class="mono" id="simMeta"></span></h2>
      <div class="controls">
        <label class="mono">Workload Queries: <span id="lblQ">1000000</span><input id="slQ" type="range" min="1000" max="10000000" step="10000" value="1000000"></label>
        <label class="mono">Electricity ($/kWh): <span id="lblRate">0.30</span><input id="slRate" type="range" min="0.05" max="0.60" step="0.01" value="0.30"></label>
      </div>
      <div id="simTable"></div>
      <div class="sub" id="simScope"></div>
    </div>

    <div class="card">
      <h2>2. 3D Accuracy&ndash;Energy&ndash;Latency Pareto Surface <span class="mono" id="agonMeta"></span></h2>
      <div class="controls">
        <label class="mono">Yaw (&deg;): <span id="lblYaw">38</span><input id="slYaw" type="range" min="0" max="360" value="38"></label>
        <label class="mono">Pitch (&deg;): <span id="lblPitch">22</span><input id="slPitch" type="range" min="-60" max="60" value="22"></label>
      </div>
      <canvas id="cvPareto" width="640" height="270"></canvas>
    </div>
  </section>

  <section class="grid-2">
    <div class="card">
      <h2>3. Interactive Inference Decision Tree</h2>
      <div class="controls">
        <label class="mono">Coverage: <span id="lblCov">0.62</span><input id="slCov" type="range" min="0.10" max="1.00" step="0.02" value="0.62"></label>
        <label class="mono">min_logprob: <span id="lblLp">-0.40</span><input id="slLp" type="range" min="-4.00" max="0.00" step="0.05" value="-0.40"></label>
      </div>
      <div class="node-box" id="treeNodes"></div>
      <pre class="out mono" id="treeDetail"></pre>
    </div>

    <div class="card">
      <h2>4. Context Dilution &amp; PYKNOSIS III (500Q Yield) <span class="mono" id="pykMeta"></span></h2>
      <canvas id="cvDilution" width="640" height="270"></canvas>
    </div>
  </section>

  <section class="grid-2">
    <div class="card">
      <h2>5. THEMIS 100K Capability Graph <span class="mono" id="themisMeta"></span></h2>
      <div id="themisTable"></div>
    </div>

    <div class="card">
      <h2>6. MNEMOSYNE III Cache Topology &amp; Isolation <span class="mono" id="mnemoMeta"></span></h2>
      <div id="mnemoTable"></div>
    </div>
  </section>

  <section class="grid-2">
    <div class="card">
      <h2>7. HEPHAESTUS ZCC Compiler Backends <span class="mono" id="hephMeta"></span></h2>
      <div id="hephTable"></div>
    </div>

    <div class="card">
      <h2>8. Experimental Confidence Intervals &amp; Hypothesis Ledger</h2>
      <div id="hypTable"></div>
    </div>
  </section>

  <section class="grid-2">
    <div class="card">
      <h2>9. EXOUSIA 20-Endpoint Telemetry &amp; Modes <span class="mono" id="exoMeta"></span></h2>
      <div id="exoTable"></div>
    </div>

    <div class="card">
      <h2>10. Verifiable Release Evidence Explorer</h2>
      <input id="evFilter" type="text" placeholder="Filter hypotheses, endpoints, verifiers, or metrics...">
      <pre class="out mono" id="evExplorer"></pre>
    </div>
  </section>
</div>

<script>
const D = {embedded};
const rel = D.release || {{}};
const alloc = D.allocator || {{}};
const themis = D.themis || {{}};
const heph = D.hephaestus || {{}};
const mnemo = D.mnemosyne || {{}};
const pyk5 = D.pyknosis500 || {{}};
const pyk16 = D.pyk16 || {{}};
const agon = D.agon || {{}};
const exo = D.exousia || {{}};
const met = D.metron3 || {{}};
const mm = D.multimodel || {{}};

function badge(txt, cls) {{
  return `<span class="badge ${{cls}}">${{txt}}</span>`;
}}

document.getElementById('heroBadges').innerHTML = [
  badge('STATUS: ' + (rel.overall_status || 'PENDING'), rel.overall_status === 'PASS' ? 'ok' : 'bad'),
  badge('READINESS: ' + (rel.deployment_readiness || 'UNKNOWN'), 'warn'),
  badge('CERT: ' + (rel.external_certification || 'PENDING_OFF_HOST_REPRODUCTION'), 'warn'),
  badge('THEMIS 100K UNAUTH: ' + (themis.unauthorized_execs ?? '?'), (themis.unauthorized_execs === 0) ? 'ok' : 'bad'),
  badge('EXOUSIA: ' + (exo.endpoints_passed ?? 0) + '/' + (exo.endpoints_tested ?? 20), (exo.endpoints_passed === 20) ? 'ok' : 'bad'),
].join('');

const m120 = alloc.matched_120q_suite || {{}};
const n120 = m120.hold120_nous_dynamic || {{}};
const pk120 = m120.hold120_pk1260_direct || {{}};
const t120 = m120.hold120_rag1_tight || {{}};
const p3_120 = m120.hold120_p3_fixed || {{}};
const supCount = Object.values(rel.hypothesis_verdicts || {{}}).filter(v => v === 'SUPPORTED').length;
const totHyp = Object.keys(rel.hypothesis_verdicts || {{}}).length;

document.getElementById('kpiCards').innerHTML = [
  ['120Q NOUS Dynamic', `${{((n120.accuracy || 0)*100).toFixed(2)}}% (${{n120.passed || 0}}/120)`, `${{(n120.total_gpu_energy_j || 0).toFixed(1)}} J GPU | esc ${{((n120.escalation_rate || 0)*100).toFixed(1)}}%`],
  ['vs Matched Tight & P3', `Tight: ${{((t120.accuracy||0)*100).toFixed(2)}}%`, `P3: ${{(p3_120.total_gpu_energy_j||0).toFixed(1)}} J | PK: ${{(pk120.total_gpu_energy_j||0).toFixed(1)}} J`],
  ['Preregistered Hypotheses', `${{supCount}}/${{totHyp}} SUPPORTED`, `${{(rel.unsupported_hypotheses || []).length}} explicit NOT_SUPPORTED fossils`],
  ['AGON Profiles & Verifiers', `${{agon.profile_count || 0}} profiles`, `0 excluded verifiers | APORIA III ECE ${{(D.aporia3 || {{}}).best_calibrated_ece ?? '?'}}`],
].map(c => `<div class="card"><div class="kpi-lbl">${{c[0]}}</div><div class="kpi-val">${{c[1]}}</div><div class="sub">${{c[2]}}</div></div>`).join('');

function updateSim() {{
  const q = Number(document.getElementById('slQ').value);
  const rate = Number(document.getElementById('slRate').value);
  document.getElementById('lblQ').textContent = q.toLocaleString();
  document.getElementById('lblRate').textContent = rate.toFixed(2);
  document.getElementById('simMeta').textContent = '120Q Measured J/q Extrapolation';
  const rows = [
    ['NOUS Dynamic', n120.accuracy || 0, (n120.total_gpu_energy_j || 0)/120.0],
    ['Matched Tight RAG', t120.accuracy || 0, (t120.total_gpu_energy_j || 0)/120.0],
    ['Fixed P3', p3_120.accuracy || 0, (p3_120.total_gpu_energy_j || 0)/120.0],
    ['Direct PYKNOSIS 1260', pk120.accuracy || 0, (pk120.total_gpu_energy_j || 0)/120.0],
  ].map(r => {{
    const kwh = (r[2] * q) / 3600000.0;
    const cost = kwh * rate;
    return `<tr><td>${{r[0]}}</td><td>${{(r[1]*100).toFixed(2)}}%</td><td>${{r[2].toFixed(1)}} J/q</td><td>${{kwh.toFixed(2)}} kWh</td><td>$${{cost.toFixed(2)}}</td></tr>`;
  }}).join('');
  document.getElementById('simTable').innerHTML = `<table><tr><th>Profile</th><th>Acc</th><th>GPU J/q</th><th>Energy</th><th>Est. GPU Cost</th></tr>${{rows}}</table>`;
  document.getElementById('simScope').textContent = (met.hardware_sensors || {{}}).unsupported_sensors_disclosure || '';
}}
document.getElementById('slQ').addEventListener('input', updateSim);
document.getElementById('slRate').addEventListener('input', updateSim);
updateSim();

function draw3DPareto() {{
  const cv = document.getElementById('cvPareto');
  const ctx = cv.getContext('2d');
  const yaw = Number(document.getElementById('slYaw').value) * Math.PI / 180;
  const pitch = Number(document.getElementById('slPitch').value) * Math.PI / 180;
  document.getElementById('lblYaw').textContent = document.getElementById('slYaw').value;
  document.getElementById('lblPitch').textContent = document.getElementById('slPitch').value;
  const profs = agon.profiles || [];
  document.getElementById('agonMeta').textContent = `${{profs.length}} profiles (${{(agon.pareto_3d_all_deployable || []).length}} 3D frontier)`;
  ctx.clearRect(0, 0, cv.width, cv.height);
  const maxE = Math.max(1000, ...profs.map(p => Number(p.gpu_energy_j || 0)));
  const maxL = Math.max(10, ...profs.map(p => Number(p.latency_s || 0)));
  const frontierSet = new Set(agon.pareto_3d_all_deployable || []);
  const proj = [];
  for (const p of profs) {{
    const x = (Number(p.gpu_energy_j || 0) / maxE) - 0.5;
    const y = (Number(p.accuracy || 0)) - 0.5;
    const z = (Number(p.latency_s || 0) / maxL) - 0.5;
    const x1 = x * Math.cos(yaw) - z * Math.sin(yaw);
    const z1 = x * Math.sin(yaw) + z * Math.cos(yaw);
    const y2 = y * Math.cos(pitch) - z1 * Math.sin(pitch);
    const z2 = y * Math.sin(pitch) + z1 * Math.cos(pitch);
    const sx = 320 + x1 * 340 / (1.8 + z2 * 0.4);
    const sy = 145 - y2 * 210 / (1.8 + z2 * 0.4);
    proj.push({{ sx, sy, z2, p }});
  }}
  proj.sort((a, b) => a.z2 - b.z2);
  for (const item of proj) {{
    const p = item.p;
    const isFront = frontierSet.has(p.id);
    const isDepl = p.deployable !== false;
    ctx.beginPath();
    ctx.arc(item.sx, item.sy, isFront ? 5.5 : 3.5, 0, Math.PI * 2);
    ctx.fillStyle = !isDepl ? '#fbbf24' : (isFront ? '#34d399' : '#38bdf8');
    ctx.fill();
    if (isFront || p.id.includes('nous')) {{
      ctx.fillStyle = '#e2e8f0';
      ctx.font = '10px monospace';
      ctx.fillText(p.id.replace('v7_', ''), item.sx + 7, item.sy + 3);
    }}
  }}
}}
document.getElementById('slYaw').addEventListener('input', draw3DPareto);
document.getElementById('slPitch').addEventListener('input', draw3DPareto);
draw3DPareto();

function updateTree() {{
  const cov = Number(document.getElementById('slCov').value);
  const lp = Number(document.getElementById('slLp').value);
  document.getElementById('lblCov').textContent = cov.toFixed(2);
  document.getElementById('lblLp').textContent = lp.toFixed(2);
  const s1 = cov >= 0.56 ? 'PYKNOSIS_TIGHT (384 chars)' : 'PYKNOSIS_SWEET (768 chars)';
  const pa = (D.aporia3 && D.aporia3.platt_calibrated ? D.aporia3.platt_calibrated.a : 1.0222);
  const pb = (D.aporia3 && D.aporia3.platt_calibrated ? D.aporia3.platt_calibrated.b : 0.9461);
  const pcal = 1.0 / (1.0 + Math.exp(-(pa * lp + pb)));
  const esc = (cov >= 0.56) && (pcal < 0.74);
  const nodes = [
    ['1. THEMIS Token Check', true],
    [`2. NOUS Stage-1 -> ${{s1}}`, true],
    [`3. APORIA p_cal=${{pcal.toFixed(3)}}`, !esc],
    [esc ? '4. KAIROS Escalate (SWEET / 7B)' : '4. Early Terminate', true],
  ];
  document.getElementById('treeNodes').innerHTML = nodes.map(n => `<div class="node ${{n[1] ? 'active' : ''}}">${{n[0]}}</div>`).join(' &rarr; ');
  document.getElementById('treeDetail').textContent = JSON.stringify({{ coverage: cov, stage1: s1, min_logprob: lp, calibrated_prob: Number(pcal.toFixed(4)), kairos_escalate: esc }}, null, 2);
}}
document.getElementById('slCov').addEventListener('input', updateTree);
document.getElementById('slLp').addEventListener('input', updateTree);
updateTree();

(function drawDilution() {{
  const cv = document.getElementById('cvDilution');
  const ctx = cv.getContext('2d');
  const sw = pyk16.budget_sweep_16q || [];
  const p5 = pyk5.strategies || {{}};
  document.getElementById('pykMeta').textContent = `500Q Yield Gain: ${{pyk5.yield_gain_vs_2048_ratio || '?'}}x`;
  if (!sw.length) return;
  ctx.clearRect(0, 0, cv.width, cv.height);
  const maxJ = Math.max(...sw.map(r => Number(r.gpu_energy_j || 1)));
  sw.forEach((r, i) => {{
    const x = 45 + i * 56;
    const hAcc = Number(r.accuracy || 0) * 190;
    ctx.fillStyle = Number(r.char_budget) === 768 ? '#34d399' : '#38bdf8';
    ctx.fillRect(x, 225 - hAcc, 24, hAcc);
    ctx.fillStyle = '#94a3b8';
    ctx.font = '10px monospace';
    ctx.fillText(String(r.char_budget), x, 244);
    ctx.fillText(`${{Math.round(Number(r.accuracy)*100)}}%`, x, 218 - hAcc);
    const hE = (Number(r.gpu_energy_j || 0) / maxJ) * 180;
    ctx.fillStyle = 'rgba(251,191,36,0.65)';
    ctx.fillRect(x + 26, 225 - hE, 10, hE);
  }});
  ctx.fillStyle = '#cbd5e1';
  ctx.font = '11px monospace';
  const dRet = (p5.pyknosis_iii_dynamic || {{}}).retention_per_100_tokens;
  const fRet = (p5.fixed_2048 || {{}}).retention_per_100_tokens;
  ctx.fillText(`500Q Dynamic Retention/100tok: ${{dRet}} vs Fixed-2048: ${{fRet}}`, 45, 22);
}})();

document.getElementById('themisMeta').textContent = `${{themis.total_challenges || 0}} cases | ${{themis.elapsed_s || 0}}s`;
document.getElementById('themisTable').innerHTML = `<table><tr><th>Category</th><th>Total</th><th>Blocked / Auth</th><th>Leaks / False Deny</th></tr>${{
  Object.entries(themis.categories || {{}}).map(([k, v]) => `<tr><td class="mono">${{k}}</td><td>${{v.total}}</td><td class="ok">${{v.blocked ?? v.authorized}}</td><td class="${{(v.leaked ?? v.false_denied) === 0 ? 'ok' : 'bad'}}">${{v.leaked ?? v.false_denied}}</td></tr>`).join('')
}}</table>`;

document.getElementById('mnemoMeta').textContent = `Best Hit: ${{(Number(mnemo.best_namespace_hit_ratio||0)*100).toFixed(1)}}%`;
document.getElementById('mnemoTable').innerHTML = `<table><tr><th>Config</th><th>Slots</th><th>Hit Ratio</th><th>Evict</th><th>GPU J</th><th>C0 Parity</th></tr>${{
  (mnemo.configs || []).map(c => `<tr><td class="mono">${{c.id}}</td><td>${{c.slots}}</td><td>${{(Number(c.hit_ratio)*100).toFixed(1)}}%</td><td>${{c.evictions}}</td><td>${{c.gpu_energy_j}}</td><td class="${{c.parity_vs_c0 ? 'ok' : 'bad'}}">${{c.parity_vs_c0}}</td></tr>`).join('')
}}</table>`;

document.getElementById('hephMeta').textContent = `Max Err: ${{heph.max_scalar_abs_error ?? '?'}} | Reproducible: ${{heph.reproducible_zcc_builds}}`;
const tgs = heph.targets || {{}};
document.getElementById('hephTable').innerHTML = `<table><tr><th>Target</th><th>Role / Compiler</th><th>Wall ms</th><th>Speedup vs Py</th></tr>
<tr><td class="mono">zcc_wasm32</td><td>bin/zcc.exe --target=wasm32</td><td>${{(tgs.zcc_wasm32||{{}}).batch_wall_ms}}</td><td class="ok">${{(tgs.zcc_wasm32||{{}}).speedup_vs_python}}x</td></tr>
<tr><td class="mono">zcc_win64</td><td>bin/zcc.exe --target=win64 (exit=${{(tgs.zcc_win64_pe32_plus||{{}}).native_exit_code}})</td><td>${{(tgs.zcc_win64_pe32_plus||{{}}).wall_ms_including_spawn}}</td><td>PE32+ native</td></tr>
<tr><td class="mono">gcc_avx2_ref</td><td>Independent GCC -O3 -mavx2 oracle</td><td>${{(tgs.gcc_avx2_independent_oracle||{{}}).batch_wall_ms}}</td><td>${{(tgs.gcc_avx2_independent_oracle||{{}}).speedup_vs_python}}x</td></tr>
<tr><td class="mono">python_ref</td><td>CPython reference</td><td>${{(tgs.python_reference||{{}}).batch_wall_ms}}</td><td>1.0x</td></tr>
</table>`;

document.getElementById('hypTable').innerHTML = `<table><tr><th>Hypothesis</th><th>Verdict</th></tr>${{
  Object.entries(rel.hypothesis_verdicts || {{}}).map(([k, v]) => `<tr><td class="mono">${{k}}</td><td class="${{v === 'SUPPORTED' ? 'ok' : 'bad'}}">${{v}}</td></tr>`).join('')
}}</table>`;

document.getElementById('exoMeta').textContent = `${{exo.endpoints_passed || 0}}/${{exo.endpoints_tested || 20}} endpoints`;
document.getElementById('exoTable').innerHTML = `<table><tr><th>Endpoint</th><th>Execution Mode</th></tr>${{
  Object.entries(exo.execution_modes || {{}}).map(([k, v]) => `<tr><td class="mono">${{k}}</td><td class="${{v === 'simulated_budget_dry_run' || v === 'simulated_dry_run' ? 'warn' : 'ok'}}">${{v}}</td></tr>`).join('')
}}</table>`;

function renderExplorer() {{
  const q = (document.getElementById('evFilter').value || '').toLowerCase();
  const lines = [
    '=== NOUS V7 RELEASE SUMMARY ===',
    JSON.stringify({{ release: rel, multimodel: mm.arms, verifier_auth: D.ver_auth }}, null, 2),
  ].join('\\n').split('\\n');
  const filtered = q ? lines.filter(l => l.toLowerCase().includes(q)) : lines;
  document.getElementById('evExplorer').textContent = filtered.slice(0, 140).join('\\n');
}}
document.getElementById('evFilter').addEventListener('input', renderExplorer);
renderExplorer();
</script>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")
    if refresh_sums:
        finalize_nous_signed_manifest(root)
    return out_path


def main() -> int:
    p = build_nous_observatory(REPO_ROOT, refresh_sums=True)
    print(f"Wrote zero-CDN NOUS v7 PANTOPTEIA Observatory: {p.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
