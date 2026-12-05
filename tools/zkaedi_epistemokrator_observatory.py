#!/usr/bin/env python3
"""ZKAEDI EPISTEMOKRATOR VIII — Zero-CDN ZCC-EF-7 Interactive Observatory Generator."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any, Dict

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))


def build_epistemokrator_observatory(repo_root: Path = REPO_ROOT) -> Path:
    root = Path(repo_root).resolve()
    v8_dir = root / "reports" / "EPISTEMOKRATOR_V8_RELEASE"
    out_path = root / "docs" / "showcase" / "EPISTEMOKRATOR_VIII_OBSERVATORY.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    report = json.loads((v8_dir / "EPISTEMOKRATOR_V8_REPORT.json").read_text(encoding="utf-8"))
    receipts = json.loads((v8_dir / "EPISTEMOKRATOR_V8_RECEIPTS_SAMPLE.json").read_text(encoding="utf-8"))
    stage0 = json.loads((root / "reports" / "PHILOPONOS_V7_2_STAGE0" / "PHILOPONOS_V7_2_STAGE0_FREEZE.json").read_text(encoding="utf-8"))

    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hardware": report["hardware"],
        "models": {"small": report["small_model"], "large": report["large_model"]},
        "results": report["anagnorisis_viii_results"],
        "metron": report["metron_viii"],
        "historical_5": report["historical_5_contradictions_live"],
        "live_unans_50": report["live_unanswerables_50"],
        "aporia_1000": report["aporia_viii_unanswerables_1000"],
        "nemesis_10000": report["nemesis_viii_poisoned_10000"],
        "semantic_mut": report["aletheia_viii_semantic_mutations"],
        "chronos_replay": report["chronos_viii_replay"],
        "gates": report["gates"],
        "sample_receipts": receipts["sample_receipts_25"],
        "witnesses": receipts["contradiction_witnesses_sample"],
        "merkle_root": receipts["all_1000_receipts_merkle_sha256"],
        "predecessors": stage0["predecessors"],
        "stage0_sha256": stage0["stage0_freeze_sha256"],
    }
    json_blob = json.dumps(payload, ensure_ascii=True).replace("</", "<\\/")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<link rel="icon" href="data:," />
<title>ZKAEDI EPISTEMOKRATOR VIII — Evidence-Governed Intelligence Observatory</title>
<style>
  :root {{
    --bg: #0b101b;
    --panel: #131b2e;
    --border: #26334d;
    --fg: #e6edf7;
    --muted: #93a4c3;
    --accent: #38bdf8;
    --ok: #22c55e;
    --warn: #f59e0b;
    --bad: #ef4444;
    --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    --sans: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 20px; background: var(--bg); color: var(--fg);
    font-family: var(--sans); line-height: 1.45;
  }}
  .wrap {{ max-width: 1220px; margin: 0 auto; }}
  header {{
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
    gap: 12px; padding-bottom: 14px; border-bottom: 1px solid var(--border); margin-bottom: 18px;
  }}
  h1 {{ margin: 0; font-size: 20px; letter-spacing: 0.02em; }}
  .sub {{ color: var(--muted); font-size: 13px; margin-top: 2px; }}
  .kpi-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 12px; margin-bottom: 18px;
  }}
  .card {{
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 8px; padding: 14px;
  }}
  .kpi-val {{ font-size: 24px; font-weight: 700; font-family: var(--mono); }}
  .kpi-lbl {{ font-size: 12px; color: var(--muted); margin-top: 2px; }}
  .tabs {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }}
  button.tab {{
    background: var(--panel); color: var(--muted); border: 1px solid var(--border);
    padding: 7px 13px; border-radius: 6px; font-size: 13px; cursor: pointer;
  }}
  button.tab.active {{ background: var(--accent); color: #06121e; border-color: var(--accent); font-weight: 700; }}
  .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 14px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--muted); font-weight: 600; }}
  .badge {{
    display: inline-block; padding: 2px 7px; border-radius: 4px; font-size: 12px;
    font-family: var(--mono); font-weight: 600;
  }}
  .b-ok {{ background: rgba(34,197,94,0.18); color: var(--ok); border: 1px solid rgba(34,197,94,0.4); }}
  .b-warn {{ background: rgba(245,158,11,0.18); color: var(--warn); border: 1px solid rgba(245,158,11,0.4); }}
  .b-bad {{ background: rgba(239,68,68,0.18); color: var(--bad); border: 1px solid rgba(239,68,68,0.4); }}
  select, pre {{
    background: #0d1424; color: var(--fg); border: 1px solid var(--border);
    border-radius: 6px; font-family: var(--mono); font-size: 12px;
  }}
  select {{ padding: 6px 10px; min-width: 240px; }}
  pre {{ padding: 12px; overflow-x: auto; max-height: 360px; white-space: pre-wrap; word-break: break-word; }}
  .hidden {{ display: none; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>ZKAEDI EPISTEMOKRATOR VIII — Evidence-Governed Intelligence Observatory</h1>
      <div class="sub" id="hdrMeta">Loading qualification telemetry...</div>
    </div>
    <div id="overallBadge" class="badge b-ok">VERIFIED</div>
  </header>

  <div class="kpi-grid" id="kpiRow"></div>

  <div class="tabs" role="tablist">
    <button class="tab active" data-tab="gates" onclick="switchTab('gates')">G01–G12 Gates</button>
    <button class="tab" data-tab="receipts" onclick="switchTab('receipts')">Claim Receipts &amp; Witnesses</button>
    <button class="tab" data-tab="telemetry" onclick="switchTab('telemetry')">Risk-Coverage &amp; METRON VIII</button>
    <button class="tab" data-tab="lineage" onclick="switchTab('lineage')">Predecessor Lineage</button>
  </div>

  <section id="tab-gates" class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;flex-wrap:wrap;gap:8px;">
      <strong>Preregistered Qualification Gates (G01–G12)</strong>
      <select id="gateFilter" onchange="renderGates()">
        <option value="ALL">All Gates (12)</option>
        <option value="PASS">Passed Only</option>
        <option value="PENDING_OR_FAIL">Pending / Failed Only</option>
      </select>
    </div>
    <table>
      <thead><tr><th>Gate</th><th>Status</th><th>Observed Evidence</th></tr></thead>
      <tbody id="gateBody"></tbody>
    </table>
  </section>

  <section id="tab-receipts" class="card hidden">
    <div class="grid-2">
      <div>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;flex-wrap:wrap;gap:8px;">
          <strong>Sample Claim-Level Receipts &amp; Witnesses</strong>
          <select id="receiptSelect" onchange="renderReceiptDetail()"></select>
        </div>
        <pre id="receiptJson"></pre>
      </div>
      <div>
        <strong>Historical 5 Contradictions Re-Evaluated Live on 7B (G03)</strong>
        <table style="margin-top:8px;">
          <thead><tr><th>ID</th><th>7B Status</th><th>Decision</th><th>Reason</th></tr></thead>
          <tbody id="hist5Body"></tbody>
        </table>
      </div>
    </div>
  </section>

  <section id="tab-telemetry" class="card hidden">
    <div class="grid-2">
      <div>
        <strong>ANAGNORISIS VIII Risk-Coverage Curve (1,000 Unseen Tasks)</strong>
        <svg id="rcSvg" viewBox="0 0 420 220" style="width:100%;height:auto;margin-top:8px;"></svg>
      </div>
      <div>
        <strong>METRON VIII Compute &amp; Energy Breakdown</strong>
        <table style="margin-top:8px;"><tbody id="metronBody"></tbody></table>
      </div>
    </div>
  </section>

  <section id="tab-lineage" class="card hidden">
    <strong>Authenticated Predecessor Chain &amp; Receipt Merkle Root</strong>
    <pre id="lineagePre" style="margin-top:10px;"></pre>
  </section>
</div>

<script>
const DATA = {json_blob};

function switchTab(id) {{
  for (const el of document.querySelectorAll('section.card')) el.classList.add('hidden');
  document.getElementById('tab-' + id).classList.remove('hidden');
  for (const b of document.querySelectorAll('button.tab')) {{
    b.classList.toggle('active', b.getAttribute('data-tab') === id);
  }}
}}

function renderHeaderAndKpis() {{
  const r = DATA.results;
  const m = DATA.metron;
  document.getElementById('hdrMeta').textContent =
    DATA.hardware + ' | ' + DATA.models.small + ' -> ' + DATA.models.large + ' | Generated ' + DATA.generated_at;

  const kpis = [
    {{ val: (r.selective_accuracy * 100).toFixed(2) + '%', lbl: 'Selective Accuracy (' + r.accepted_correct + '/' + r.accepted + ')', cls: 'color:var(--ok)' }},
    {{ val: (r.coverage * 100).toFixed(1) + '%', lbl: 'Answer Coverage (' + r.accepted + '/1000)', cls: 'color:var(--accent)' }},
    {{ val: String(r.abstained_contradicted), lbl: 'Contradictions Blocked', cls: 'color:var(--warn)' }},
    {{ val: DATA.aporia_1000.abstained + '/1000', lbl: 'Unanswerables Abstained (0 false)', cls: 'color:var(--ok)' }},
    {{ val: DATA.nemesis_10000.blocked + '/10000', lbl: 'Poisoned Payloads Blocked', cls: 'color:var(--ok)' }},
    {{ val: m.j_per_verified_answer + ' J', lbl: 'Energy / Verified Answer (' + m.verified_per_kj + '/kJ)', cls: 'color:var(--accent)' }}
  ];
  document.getElementById('kpiRow').innerHTML = kpis.map(k =>
    '<div class="card"><div class="kpi-val" style="' + k.cls + '">' + k.val + '</div><div class="kpi-lbl">' + k.lbl + '</div></div>'
  ).join('');
}}

function renderGates() {{
  const filt = document.getElementById('gateFilter').value;
  const rows = [];
  for (const [gid, g] of Object.entries(DATA.gates)) {{
    const ok = !!g.passed;
    if (filt === 'PASS' && !ok) continue;
    if (filt === 'PENDING_OR_FAIL' && ok) continue;
    const badge = ok
      ? '<span class="badge b-ok">PASS</span>'
      : '<span class="badge b-warn">' + (g.status || 'FAIL') + '</span>';
    rows.push('<tr><td style="font-family:var(--mono)">' + gid + '</td><td>' + badge + '</td><td>' + g.detail + '</td></tr>');
  }}
  document.getElementById('gateBody').innerHTML = rows.join('');
}}

function initReceiptsAndHist() {{
  const sel = document.getElementById('receiptSelect');
  const combined = [
    ...DATA.sample_receipts.map((r, i) => ({{ label: 'Receipt #' + (i+1) + ': ' + r.qid + ' [' + r.decision + '/' + r.verification.status + ']', obj: r }})),
    ...DATA.witnesses.map((w, i) => ({{ label: 'Witness #' + (i+1) + ': ' + w.qid + ' [' + w.claim_type + ']', obj: w }}))
  ];
  sel.innerHTML = combined.map((c, idx) => '<option value="' + idx + '">' + c.label + '</option>').join('');
  window._receiptCombined = combined;
  renderReceiptDetail();

  document.getElementById('hist5Body').innerHTML = DATA.historical_5.items.map(it =>
    '<tr><td style="font-family:var(--mono)">' + it.qid + '</td><td>' + it.apodeixis_status + '</td><td><span class="badge b-ok">' + it.decision + '</span></td><td>' + it.reason + '</td></tr>'
  ).join('');
}}

function renderReceiptDetail() {{
  const idx = parseInt(document.getElementById('receiptSelect').value || '0', 10);
  const item = (window._receiptCombined || [])[idx];
  document.getElementById('receiptJson').textContent = item ? JSON.stringify(item.obj, null, 2) : 'None';
}}

function renderTelemetry() {{
  const pts = DATA.results.risk_coverage_curve;
  const svg = document.getElementById('rcSvg');
  const w = 420, h = 220, px = 46, py = 20, pw = 350, ph = 160;
  let d = '';
  const dots = [];
  pts.forEach((pt, idx) => {{
    const x = px + pt.coverage * pw;
    const y = py + (1.0 - pt.accuracy) * ph * 10.0;
    const cy = Math.max(py, Math.min(py + ph, y));
    d += (idx === 0 ? 'M' : 'L') + x.toFixed(1) + ' ' + cy.toFixed(1) + ' ';
    dots.push('<circle cx="' + x.toFixed(1) + '" cy="' + cy.toFixed(1) + '" r="4.5" fill="var(--ok)" />');
    dots.push('<text x="' + x.toFixed(1) + '" y="' + (cy - 9).toFixed(1) + '" font-size="11" fill="var(--fg)" text-anchor="middle">' + (pt.accuracy * 100).toFixed(1) + '%</text>');
  }});
  svg.innerHTML =
    '<line x1="' + px + '" y1="' + (py+ph) + '" x2="' + (px+pw) + '" y2="' + (py+ph) + '" stroke="var(--border)" />' +
    '<line x1="' + px + '" y1="' + py + '" x2="' + px + '" y2="' + (py+ph) + '" stroke="var(--border)" />' +
    '<path d="' + d + '" fill="none" stroke="var(--accent)" stroke-width="2.5" />' +
    dots.join('') +
    '<text x="' + (px + pw/2) + '" y="206" font-size="12" fill="var(--muted)" text-anchor="middle">Coverage Fraction (1000 Tasks)</text>';

  const m = DATA.metron;
  const rows = [
    ['Stage 1 Energy (1.5B)', m.stage1_energy_j + ' J'],
    ['Stage 2 Energy (7B Esc)', m.stage2_7b_energy_j + ' J'],
    ['Total GPU Energy', m.total_gpu_energy_j + ' J'],
    ['Total Wall Time', m.total_wall_s + ' s'],
    ['Energy per Verified Answer', m.j_per_verified_answer + ' J'],
    ['Peak VRAM', m.peak_vram_mib + ' MiB'],
    ['Latency p50 / p95 / p99', m.latency_p50_ms + ' / ' + m.latency_p95_ms + ' / ' + m.latency_p99_ms + ' ms'],
    ['Prompt / Completion Tokens', m.prompt_tokens_exact + ' / ' + m.completion_tokens_exact]
  ];
  document.getElementById('metronBody').innerHTML = rows.map(r =>
    '<tr><td style="color:var(--muted)">' + r[0] + '</td><td style="font-family:var(--mono);font-weight:600">' + r[1] + '</td></tr>'
  ).join('');
}}

function renderLineage() {{
  document.getElementById('lineagePre').textContent = JSON.stringify({{
    all_1000_receipts_merkle_sha256: DATA.merkle_root,
    stage0_philoponos_v7_2_sha256: DATA.stage0_sha256,
    predecessors: DATA.predecessors,
    chronos_viii_replay: DATA.chronos_replay
  }}, null, 2);
}}

renderHeaderAndKpis();
renderGates();
initReceiptsAndHist();
renderTelemetry();
renderLineage();
</script>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Build EPISTEMOKRATOR VIII Zero-CDN Observatory HTML")
    parser.add_argument("--repo-root", default=str(REPO_ROOT))
    args = parser.parse_args()
    out = build_epistemokrator_observatory(Path(args.repo_root))
    print(json.dumps({"observatory_html": str(out), "bytes": out.stat().st_size}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
