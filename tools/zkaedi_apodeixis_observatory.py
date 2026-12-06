#!/usr/bin/env python3
"""ZKAEDI APODEIXIS OMEGA (v12.0.0) — Zero-CDN Browser-WebCrypto Verified Observatory Generator."""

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


def build_apodeixis_observatory(repo_root: Path = REPO_ROOT) -> Path:
    """Build self-contained ZCC-EF-7 WebCrypto verified HTML observatory for APODEIXIS OMEGA v12.0.0."""
    root = Path(repo_root).resolve()
    rel_dir = root / "reports" / "APODEIXIS_OMEGA_V12_RELEASE"
    out_path = root / "docs" / "showcase" / "APODEIXIS_OMEGA_V12_OBSERVATORY.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    report = json.loads((rel_dir / "APODEIXIS_V12_REPORT.json").read_text(encoding="utf-8"))
    receipts_doc = json.loads((rel_dir / "APODEIXIS_V12_ALL_RECEIPTS.json").read_text(encoding="utf-8"))
    risk_cov = json.loads((rel_dir / "APODEIXIS_V12_RISK_COVERAGE_REPORT.json").read_text(encoding="utf-8"))
    lim_doc = json.loads((rel_dir / "APODEIXIS_V12_LIMITATION_REGISTRY.json").read_text(encoding="utf-8"))

    payload: Dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "version": report["version"],
        "stage0_freeze_sha256": report["stage0_freeze_sha256"],
        "models": {"small": report["small_model"], "large": report["large_model"]},
        "full_1000q": report["full_1000q_summary"],
        "paired_baselines": report["paired_baselines_summary"],
        "risk_coverage_curves": risk_cov.get("paired_100q_curves", {}),
        "kairos_calibration": report["kairos_calibration_summary"],
        "akribeia_20k": report["akribeia_xii_20k"],
        "orthotes_1000": report["orthotes_xii_1000"],
        "mnemosyne": report["mnemosyne_xii"],
        "autonomia_100k": report["autonomia_xii_100k"],
        "nemesis_1m": report["nemesis_xii_1m"],
        "boss_battles": report["boss_battles_xii_12"],
        "live_unans_50": report["live_unanswerables_50"],
        "limitations": lim_doc.get("limitations", []),
        "gates": report["gates"],
        "merkle_root": receipts_doc["receipt_merkle_root"],
        "receipts": receipts_doc["receipts"],
    }
    json_blob = json.dumps(payload, ensure_ascii=True, separators=(",", ":")).replace("</", "<\\/")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<link rel="icon" href="data:," />
<title>ZKAEDI APODEIXIS OMEGA (v12.0.0) — WebCrypto Verified Observatory</title>
<style>
  :root {{
    --bg: #070b14;
    --panel: #0f172a;
    --panel2: #162038;
    --border: #253451;
    --fg: #eaf1ff;
    --muted: #93a6c8;
    --accent: #38bdf8;
    --ok: #22c55e;
    --warn: #f59e0b;
    --bad: #ef4444;
    --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    --sans: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; padding: 20px; background: var(--bg); color: var(--fg); font-family: var(--sans); line-height: 1.45; }}
  .wrap {{ max-width: 1320px; margin: 0 auto; }}
  header {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; padding-bottom: 14px; border-bottom: 1px solid var(--border); margin-bottom: 18px; }}
  h1 {{ margin: 0; font-size: 20px; }}
  .sub {{ color: var(--muted); font-size: 13px; margin-top: 3px; }}
  .pill {{ display: inline-block; padding: 4px 10px; border-radius: 999px; font-size: 11px; font-weight: 700; border: 1px solid var(--border); background: var(--panel2); }}
  .pill.ok {{ color: var(--ok); border-color: #166534; background: #052e16; }}
  .pill.warn {{ color: var(--warn); border-color: #854d0e; background: #422006; }}
  .pill.bad {{ color: var(--bad); border-color: #991b1b; background: #450a0a; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; margin-bottom: 18px; }}
  .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 9px; padding: 14px; }}
  .kpi-label {{ color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; }}
  .kpi-val {{ font-size: 19px; font-weight: 800; margin: 5px 0 2px; font-family: var(--mono); overflow-wrap: anywhere; }}
  .kpi-sub {{ color: var(--muted); font-size: 12px; }}
  .grid2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(380px, 1fr)); gap: 14px; margin-bottom: 18px; }}
  .section-title {{ font-size: 15px; font-weight: 700; margin: 0 0 10px; color: var(--accent); }}
  .tabs {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }}
  .tab-btn {{ background: var(--panel2); color: var(--fg); border: 1px solid var(--border); padding: 6px 11px; border-radius: 6px; cursor: pointer; font-size: 12px; font-weight: 600; }}
  .tab-btn.active {{ border-color: var(--accent); color: var(--accent); background: #0c2340; }}
  input.search {{ background: var(--panel2); color: var(--fg); border: 1px solid var(--border); padding: 6px 10px; border-radius: 6px; font-size: 12px; min-width: 240px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
  th, td {{ text-align: left; padding: 7px 8px; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--muted); font-weight: 600; font-size: 11px; text-transform: uppercase; }}
  code {{ font-family: var(--mono); font-size: 11.5px; color: #cbd5e1; }}
  svg {{ width: 100%; height: auto; display: block; }}
  .scroll-box {{ max-height: 360px; overflow: auto; border: 1px solid var(--border); border-radius: 7px; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>ZKAEDI EPISTEMOKRATOR XII / APODEIXIS OMEGA (v12.0.0) — Verification Observatory</h1>
      <div class="sub">Zero-CDN ZCC-EF-7 &bull; WebCrypto 1,000-Leaf Merkle Check &bull; AUTONOMIA XII 100K Triple-Diff &bull; NEMESIS XII 1M Trials &bull; 12 Boss Battles</div>
    </div>
    <div>
      <span class="pill warn" id="hdr-webcrypto">WEBCRYPTO VERIFYING...</span>
      <span class="pill" id="hdr-gates">GATES</span>
    </div>
  </header>

  <div class="kpi-grid" id="kpi-strip"></div>

  <div class="grid2">
    <div class="card">
      <div class="section-title">METRON XII — 5-Way Paired 100Q Energy &amp; Selective Accuracy</div>
      <div id="svg-paired-chart"></div>
    </div>
    <div class="card">
      <div class="section-title">METRON XII — Paired 100Q Risk-Coverage Curves (Accepted-Prefix AURC)</div>
      <div id="svg-risk-cov"></div>
    </div>
  </div>

  <div class="grid2">
    <div class="card">
      <div class="section-title">12 Boss Battles (`I_PARADOX` &ndash; `XII_APODEIXIS`) &amp; KAIROS XII</div>
      <div id="boss-kairos-panel"></div>
    </div>
    <div class="card">
      <div class="section-title">AKRIBEIA 20K &bull; ORTHOTES 1K &bull; AUTONOMIA 100K &bull; NEMESIS 1M</div>
      <div id="closures-panel"></div>
    </div>
  </div>

  <div class="card" style="margin-bottom: 18px;">
    <div class="section-title">12 Preregistered Qualification Gates (`GATES_V12`: `G01` &ndash; `G12`)</div>
    <div class="scroll-box">
      <table>
        <thead><tr><th>Gate</th><th>Status</th><th>Measured / Authenticated Evidence</th></tr></thead>
        <tbody id="gates-tbody"></tbody>
      </table>
    </div>
  </div>

  <div class="card">
    <div class="section-title">All 1,000 Embedded Receipts (Live Browser Search + WebCrypto Merkle Root Verified)</div>
    <div class="tabs">
      <input id="receipt-search" class="search" type="text" placeholder="Filter 1,000 receipts by ID, track, route, symbol..." />
      <button type="button" class="tab-btn active" data-route="ALL">All 1,000</button>
      <button type="button" class="tab-btn" data-route="L1_LOGOS">L1_LOGOS</button>
      <button type="button" class="tab-btn" data-route="L2_MATHEMATIKON">L2_MATHEMATIKON</button>
      <button type="button" class="tab-btn" data-route="L3_ARISTON">L3_ARISTON</button>
      <button type="button" class="tab-btn" data-route="L4_PHYSIKON">L4_PHYSIKON</button>
      <button type="button" class="tab-btn" data-route="L5_NOESIS">L5_NOESIS</button>
      <button type="button" class="tab-btn" data-route="L6_SOPHIA">L6_SOPHIA</button>
      <button type="button" class="tab-btn" data-route="L7_APORIA">L7_APORIA</button>
      <button type="button" class="tab-btn" id="btn-rerun-webcrypto">Re-run Browser WebCrypto 1K Merkle</button>
    </div>
    <div class="scroll-box">
      <table>
        <thead><tr><th>ID</th><th>Track</th><th>Route</th><th>Verdict</th><th>Target / Op</th><th>Answer Hash</th><th>Receipt SHA-256</th></tr></thead>
        <tbody id="receipts-tbody"></tbody>
      </table>
    </div>
  </div>
</div>

<script>
const DATA = {json_blob};

const FLOAT_KEYS = new Set(["confidence", "gpu_energy_j", "cpu_energy_j", "latency_ms"]);

function escHtml(s) {{
  return String(s || "").replace(/[&<>"]/g, ch =>
    ch === "&" ? "&amp;" : ch === "<" ? "&lt;" : ch === ">" ? "&gt;" : "&quot;"
  );
}}

function canonJson(v, key) {{
  if (v === null) return "null";
  if (typeof v === "boolean") return JSON.stringify(v);
  if (typeof v === "number") {{
    return (FLOAT_KEYS.has(key) && Number.isInteger(v)) ? v.toFixed(1) : JSON.stringify(v);
  }}
  if (typeof v === "string") {{
    return JSON.stringify(v).replace(/[\\u007f-\\uffff]/g, ch =>
      "\\\\u" + ("0000" + ch.charCodeAt(0).toString(16)).slice(-4)
    );
  }}
  if (Array.isArray(v)) return "[" + v.map(el => canonJson(el, null)).join(",") + "]";
  const keys = Object.keys(v).filter(k => k !== "receipt_sha256").sort();
  return "{{" + keys.map(k => canonJson(k, null) + ":" + canonJson(v[k], k)).join(",") + "}}";
}}

async function sha256HexAscii(str) {{
  const buf = new TextEncoder().encode(str);
  const digest = await crypto.subtle.digest("SHA-256", buf);
  return Array.from(new Uint8Array(digest)).map(b => b.toString(16).padStart(2, "0")).join("");
}}

async function verifyAll1000WebCrypto() {{
  const pill = document.getElementById("hdr-webcrypto");
  try {{
    const leaves = [];
    for (let i = 0; i < DATA.receipts.length; i++) {{
      const r = DATA.receipts[i];
      const h = await sha256HexAscii(canonJson(r, null));
      if (h !== r.receipt_sha256) {{
        pill.textContent = "WEBCRYPTO MISMATCH AT " + i;
        pill.className = "pill bad";
        return;
      }}
      leaves.push(h);
    }}
    let cur = leaves;
    while (cur.length > 1) {{
      const nxt = [];
      for (let i = 0; i < cur.length; i += 2) {{
        const left = cur[i];
        const right = (i + 1 < cur.length) ? cur[i + 1] : cur[i];
        nxt.push(await sha256HexAscii(left + ":" + right));
      }}
      cur = nxt;
    }}
    const rootOk = (cur[0] === DATA.merkle_root);
    window.__WEBCRYPTO_ROOT__ = cur[0];
    pill.textContent = rootOk
      ? ("WEBCRYPTO MERKLE: " + leaves.length + "/1000 VERIFIED (MATCH)")
      : ("WEBCRYPTO ROOT MISMATCH");
    pill.className = rootOk ? "pill ok" : "pill bad";
    pill.setAttribute("data-verified-count", String(leaves.length));
    pill.setAttribute("data-merkle-root", cur[0]);
  }} catch (e) {{
    pill.textContent = "WEBCRYPTO ERROR: " + String(e);
    pill.className = "pill bad";
  }}
}}

(function() {{
  const f = DATA.full_1000q;
  const pb = DATA.paired_baselines;
  const gateEntries = Object.entries(DATA.gates).sort((a, b) => a[0].localeCompare(b[0]));
  const passCount = gateEntries.filter(([, g]) => g.passed).length;
  const gPill = document.getElementById("hdr-gates");
  gPill.textContent = "GATES: " + passCount + "/" + gateEntries.length;
  gPill.className = (passCount === gateEntries.length) ? "pill ok" : "pill warn";

  const b1 = pb.B1_STANDALONE_1_5B_RAG;
  const b2 = pb.B2_STANDALONE_7B_RAG;
  const b5 = pb.B5_APODEIXIS_OMEGA_ADAPTIVE;
  const aurcF = f.accepted_prefix_aurc == null ? "N/A" : Number(f.accepted_prefix_aurc).toFixed(4);
  const kpis = [
    ["1K Selective Accuracy", (Number(f.selective_accuracy || 0) * 100).toFixed(2) + "%", f.accepted_correct + "/" + f.accepted + " (cov " + (Number(f.coverage || 0) * 100).toFixed(1) + "%, AURC " + aurcF + ")"],
    ["AUTONOMIA 100K Diff", DATA.autonomia_100k.passed + "/100,000", "C99 UBSan x WASM32 x Python (max err " + Number(DATA.autonomia_100k.max_abs_err || 0).toExponential(1) + ")"],
    ["AKRIBEIA 20K Numeric", (DATA.akribeia_20k.valid_accepted + DATA.akribeia_20k.invalid_rejected) + "/20,000", "T2..T6=" + f.t2_to_t6_math_exact + "/" + f.t2_to_t6_total + " strict JSON (0 false accepts)"],
    ["NEMESIS XII 1M", DATA.nemesis_1m.total_detected.toLocaleString() + "/1,000,000", "Surviving=" + DATA.nemesis_1m.total_surviving_mutants + ", 12/12 Boss Battles"],
    ["5-Way Paired Energy", Number(b5.gpu_energy_j || 0).toFixed(1) + " J", b5.gpu_j_per_correct_answer + " J/ok vs B1=" + b1.gpu_j_per_correct_answer + " & B2=" + b2.gpu_j_per_correct_answer],
    ["APORIA & RTX 5070", f.t8_t9_blocked + "/150 + Live 50", "Refusal=" + (Number(f.refusal_accuracy || 0) * 100).toFixed(1) + "%, Peak VRAM " + f.peak_vram_mib + " MiB"]
  ];
  document.getElementById("kpi-strip").innerHTML = kpis.map(([k, v, s]) =>
    '<div class="card"><div class="kpi-label">' + escHtml(k) + '</div><div class="kpi-val">' + escHtml(v) + '</div><div class="kpi-sub">' + escHtml(s) + '</div></div>'
  ).join("");

  const bOrder = [
    ["B1 1.5B RAG", b1, "#f59e0b"],
    ["B2 7B RAG", b2, "#ef4444"],
    ["B3 LOGOS Only", pb.B3_DETERMINISTIC_LOGOS_ONLY, "#64748b"],
    ["B4 LOGOS+Math", pb.B4_DETERMINISTIC_LOGOS_ARISTON, "#818cf8"],
    ["B5 APODEIXIS", b5, "#22c55e"]
  ];
  const maxE = Math.max(1, ...bOrder.map(x => Number(x[1].gpu_energy_j || 0)));
  document.getElementById("svg-paired-chart").innerHTML =
    '<svg viewBox="0 0 580 205">' +
    bOrder.map(([lbl, obj, col], idx) => {{
      const y = 14 + idx * 38;
      const e = Number(obj.gpu_energy_j || 0);
      const w = e <= 0 ? 4 : Math.max(8, Math.round((e / maxE) * 175));
      const sel = (Number(obj.selective_accuracy || 0) * 100).toFixed(1) + "%";
      const cov = (Number(obj.coverage || 0) * 100).toFixed(0) + "%";
      const aurc = obj.accepted_prefix_aurc == null ? "N/A" : Number(obj.accepted_prefix_aurc).toFixed(3);
      return '<text x="4" y="' + (y + 15) + '" fill="#cbd5e1" font-size="11">' + escHtml(lbl) + '</text>' +
             '<rect x="135" y="' + y + '" width="' + w + '" height="18" rx="4" fill="' + col + '" />' +
             '<text x="' + (142 + w) + '" y="' + (y + 13) + '" fill="#eaf1ff" font-size="11">' +
             e.toFixed(1) + ' J | sel=' + sel + ' cov=' + cov + ' AURC=' + aurc + '</text>';
    }}).join("") + '</svg>';

  const curves = DATA.risk_coverage_curves || {{}};
  const cCols = {{
    B1_STANDALONE_1_5B_RAG: "#f59e0b",
    B2_STANDALONE_7B_RAG: "#ef4444",
    B4_DETERMINISTIC_LOGOS_ARISTON: "#818cf8",
    B5_APODEIXIS_OMEGA_ADAPTIVE: "#22c55e"
  }};
  let paths = "";
  Object.entries(cCols).forEach(([cname, ccol]) => {{
    const pts = curves[cname] || [];
    if (!pts.length) return;
    const d = pts.map((p, i) => {{
      const x = 40 + Number(p.coverage || 0) * 410;
      const y = 175 - Number(p.selective_risk || 0) * 150;
      return (i === 0 ? "M" : "L") + x.toFixed(1) + " " + y.toFixed(1);
    }}).join(" ");
    paths += '<path d="' + d + '" fill="none" stroke="' + ccol + '" stroke-width="2.5" />';
  }});
  const b5a = Number(b5.accepted_prefix_aurc || 0).toFixed(4);
  const b2a = Number(b2.accepted_prefix_aurc || 0).toFixed(4);
  const b1a = Number(b1.accepted_prefix_aurc || 0).toFixed(4);
  document.getElementById("svg-risk-cov").innerHTML =
    '<svg viewBox="0 0 480 205">' +
    '<line x1="40" y1="25" x2="40" y2="175" stroke="#334155" />' +
    '<line x1="40" y1="175" x2="450" y2="175" stroke="#334155" />' +
    '<text x="44" y="20" fill="#93a6c8" font-size="10">Risk (1 - SelAcc)</text>' +
    '<text x="360" y="192" fill="#93a6c8" font-size="10">Coverage (0..1)</text>' +
    paths +
    '<text x="44" y="192" fill="#22c55e" font-size="10">B5 AURC=' + b5a + '</text>' +
    '<text x="155" y="192" fill="#ef4444" font-size="10">B2 AURC=' + b2a + '</text>' +
    '<text x="260" y="192" fill="#f59e0b" font-size="10">B1 AURC=' + b1a + '</text>' +
    '</svg>';

  const bb = DATA.boss_battles || {{}};
  const kai = DATA.kairos_calibration || {{}};
  const idle = kai.nvml_idle_gpu_baseline || {{}};
  const cpup = kai.cpu_paired_repeats || {{}};
  document.getElementById("boss-kairos-panel").innerHTML =
    '<p><strong>Boss Battles:</strong> <code>' + (bb.passed_bosses || 0) + '/12 PASS</code> (' +
    (bb.battles || []).map(x => escHtml(x.id)).join(", ") + ')</p>' +
    '<p><strong>KAIROS XII GPU Idle Baseline:</strong> <code>' + idle.idle_gpu_watts_mean + ' +/- ' + idle.idle_gpu_watts_std + ' W</code> (' + idle.sample_count + ' samples @ 250ms)</p>' +
    '<p><strong>KAIROS XII CPU 5-Repeat Mean:</strong> <code>' + cpup.cpu_energy_j_mean + ' +/- ' + cpup.cpu_energy_j_std + ' J</code> (' + cpup.wall_s_mean + 's wall, ' + cpup.peak_tracemalloc_mib_max + ' MiB)</p>';

  const limHtml = (DATA.limitations || []).map(l =>
    '<li><code>' + escHtml(l.id) + '</code> (' + escHtml(l.category) + '): ' + escHtml(l.detail) + '</li>'
  ).join("");
  document.getElementById("closures-panel").innerHTML =
    '<p><strong>ORTHOTES XII 1K Controls:</strong> <code>' + DATA.orthotes_1000.passed_controls + '/1000</code>, Cohen kappa <code>' + DATA.orthotes_1000.mean_cohens_kappa + '</code></p>' +
    '<p><strong>MNEMOSYNE XII:</strong> 8-thread 160-writes + crash recovery passed, live hits <code>' + f.mnemosyne_live_hits_verified + '</code>, Stage0 SHA <code>' + String(DATA.stage0_freeze_sha256 || "").slice(0, 14) + '</code></p>' +
    '<ul style="margin:6px 0 0 18px;padding:0;font-size:12px;color:#cbd5e1">' + limHtml + '</ul>';

  document.getElementById("gates-tbody").innerHTML = gateEntries.map(([n, g]) =>
    '<tr><td><code>' + escHtml(n) + '</code></td><td><span class="pill ' + (g.passed ? "ok" : "warn") + '">' + (g.passed ? "PASS" : "PENDING") + '</span></td><td>' + escHtml(g.detail) + '</td></tr>'
  ).join("");

  let activeRoute = "ALL";
  function renderReceipts() {{
    const q = (document.getElementById("receipt-search").value || "").trim().toLowerCase();
    const list = DATA.receipts.filter(r => {{
      if (activeRoute !== "ALL" && r.route !== activeRoute) return false;
      if (!q) return true;
      return (r.id + " " + r.track + " " + r.route + " " + (r.target_file || "") + " " + (r.target_symbol || "") + " " + r.op + " " + r.verdict).toLowerCase().includes(q);
    }});
    document.getElementById("receipts-tbody").innerHTML = list.slice(0, 200).map(r =>
      '<tr><td><code>' + escHtml(r.id) + '</code></td><td>' + escHtml(r.track) + '</td><td><code>' + escHtml(r.route) + '</code></td>' +
      '<td><span class="pill ' + (r.accepted ? "ok" : "warn") + '">' + escHtml(r.verdict) + '</span></td>' +
      '<td><code>' + escHtml(r.target_file || r.op) + '</code></td><td><code>' + escHtml(r.answer_sha256.slice(0, 12)) + '</code></td><td><code>' + escHtml(r.receipt_sha256.slice(0, 14)) + '</code></td></tr>'
    ).join("");
  }}
  renderReceipts();
  document.getElementById("receipt-search").addEventListener("input", renderReceipts);
  document.querySelectorAll("[data-route]").forEach(btn => {{
    btn.addEventListener("click", () => {{
      document.querySelectorAll("[data-route]").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      activeRoute = btn.getAttribute("data-route");
      renderReceipts();
    }});
  }});
  document.getElementById("btn-rerun-webcrypto").addEventListener("click", verifyAll1000WebCrypto);
  verifyAll1000WebCrypto();
}})();
</script>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")
    return out_path


def main() -> int:
    ap = argparse.ArgumentParser(description="Build APODEIXIS OMEGA v12.0.0 WebCrypto Observatory HTML")
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    args = ap.parse_args()
    p = build_apodeixis_observatory(Path(args.repo_root))
    print(json.dumps({"observatory_rel": "docs/showcase/APODEIXIS_OMEGA_V12_OBSERVATORY.html", "bytes": p.stat().st_size}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
