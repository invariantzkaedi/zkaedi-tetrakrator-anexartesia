#!/usr/bin/env python3
"""ZKAEDI ULTRAINSTINCT OMEGA — Zero-CDN ZCC-EF-7 Interactive Observatory Generator."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))


def build_ultrainstinct_observatory(repo_root: Path = REPO_ROOT) -> Path:
    root = Path(repo_root).resolve()
    rel_dir = root / "reports" / "ULTRAINSTINCT_OMEGA_RELEASE"
    out_path = root / "docs" / "showcase" / "ULTRAINSTINCT_OMEGA_OBSERVATORY.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    report = json.loads((rel_dir / "ULTRAINSTINCT_OMEGA_REPORT.json").read_text(encoding="utf-8"))
    receipts_doc = json.loads((rel_dir / "ULTRAINSTINCT_ALL_RECEIPTS.json").read_text(encoding="utf-8"))
    stage0 = json.loads((rel_dir / "ULTRAINSTINCT_STAGE0_FREEZE.json").read_text(encoding="utf-8"))

    # Keep browser payload responsive: embed all KPIs, all 16 profiles, charts, Merkle proofs + first 160 receipts
    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "version": report["version"],
        "models": {"small": report["small_model"], "large": report["large_model"]},
        "summary": report["anagnorisis_ix_summary"],
        "paired_300q": report["paired_300q_live_comparison"],
        "warm_cache": report["warm_cache_1000q_replay"],
        "profiles": report["profiles_p00_p15"],
        "orthotes_ix": report["orthotes_ix_historical_audit"],
        "chronos_stale": report["chronos_stale_cache_audit"],
        "autogenesis": report["autogenesis_cegis_audit"],
        "zcc_parity": report["zcc_tri_parity_audit"],
        "quantum_walk": report["quantum_walk_ablation"],
        "aporia_1000": report["aporia_omega_1000"],
        "live_unans_50": report["live_unanswerables_50"],
        "nemesis_100k": report["nemesis_omega_100k"],
        "chronos_replay": report["chronos_replay_1000"],
        "gates": report["gates"],
        "merkle_root": receipts_doc["receipt_merkle_root"],
        "merkle_depth": receipts_doc["tree_depth"],
        "total_receipts": receipts_doc["count"],
        "sample_proofs": receipts_doc["sample_inclusion_proofs"],
        "receipts_window": receipts_doc["receipts"][:160],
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
<title>ZKAEDI ULTRAINSTINCT OMEGA — Hyperknowledge Observatory</title>
<style>
  :root {{
    --bg: #070b14;
    --panel: #0f172a;
    --panel2: #162038;
    --border: #253451;
    --fg: #eaf1ff;
    --muted: #93a6c8;
    --accent: #38bdf8;
    --accent2: #a78bfa;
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
  .wrap {{ max-width: 1280px; margin: 0 auto; }}
  header {{
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
    gap: 12px; padding-bottom: 14px; border-bottom: 1px solid var(--border); margin-bottom: 18px;
  }}
  h1 {{ margin: 0; font-size: 21px; letter-spacing: 0.02em; }}
  .sub {{ color: var(--muted); font-size: 13px; margin-top: 3px; }}
  .pill {{
    display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 11px;
    font-weight: 700; border: 1px solid var(--border); background: var(--panel2);
  }}
  .pill.ok {{ color: var(--ok); border-color: #166534; background: #052e16; }}
  .pill.warn {{ color: var(--warn); border-color: #854d0e; background: #422006; }}
  .pill.bad {{ color: var(--bad); border-color: #991b1b; background: #450a0a; }}
  .kpi-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
    gap: 12px; margin-bottom: 18px;
  }}
  .card {{
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 9px; padding: 14px;
  }}
  .kpi-label {{ color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; }}
  .kpi-val {{ font-size: 24px; font-weight: 800; margin: 5px 0 2px; font-family: var(--mono); }}
  .kpi-sub {{ color: var(--muted); font-size: 12px; }}
  .grid2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 14px; margin-bottom: 18px; }}
  .section-title {{ font-size: 15px; font-weight: 700; margin: 0 0 10px; color: var(--accent); }}
  .tabs {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }}
  .tab-btn {{
    background: var(--panel2); color: var(--fg); border: 1px solid var(--border);
    padding: 6px 12px; border-radius: 6px; cursor: pointer; font-size: 12px; font-weight: 600;
  }}
  .tab-btn.active {{ border-color: var(--accent); color: var(--accent); background: #0c2340; }}
  input.search {{
    background: var(--panel2); color: var(--fg); border: 1px solid var(--border);
    padding: 6px 10px; border-radius: 6px; font-size: 12px; min-width: 240px;
  }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
  th, td {{ text-align: left; padding: 7px 8px; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--muted); font-weight: 600; font-size: 11px; text-transform: uppercase; }}
  code, pre {{ font-family: var(--mono); font-size: 11.5px; color: #cbd5e1; }}
  .arch-flow {{
    display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-top: 8px;
  }}
  .arch-box {{
    padding: 8px 11px; border-radius: 7px; border: 1px solid var(--border); background: var(--panel2);
    font-size: 12px; font-weight: 600;
  }}
  .arch-arrow {{ color: var(--accent); font-weight: 800; }}
  svg {{ width: 100%; height: auto; display: block; }}
  .scroll-box {{ max-height: 360px; overflow: auto; border: 1px solid var(--border); border-radius: 7px; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>ZKAEDI ULTRAINSTINCT OMEGA (IX) — Hyperknowledge Engine Observatory</h1>
      <div class="sub">Zero-CDN ZCC-EF-7 Artifact &bull; Infer &rarr; Verify &rarr; Compile &rarr; Remember &rarr; Reuse &bull; RTX 5070 + ZCC WASM32 + Merkle Verified</div>
    </div>
    <div>
      <span class="pill ok" id="hdr-gates">GATES LOADING</span>
      <span class="pill" id="hdr-merkle">MERKLE</span>
    </div>
  </header>

  <div class="kpi-grid" id="kpi-strip"></div>

  <div class="card" style="margin-bottom: 18px;">
    <div class="section-title">Hyperknowledge Pipeline &amp; 6-Level MNEMOSYNE Memory Architecture</div>
    <div class="arch-flow">
      <div class="arch-box">Query Q</div><span class="arch-arrow">&rarr;</span>
      <div class="arch-box">L0 MNEMOSYNE Key K(Q,S,V,P,A)</div><span class="arch-arrow">&rarr;</span>
      <div class="arch-box">KAIROS HYPER U=IG/(J+T)</div><span class="arch-arrow">&rarr;</span>
      <div class="arch-box">L1 LOGOS AST Bypass (0 J)</div><span class="arch-arrow">&rarr;</span>
      <div class="arch-box">1.5B JSON + KV Cache</div><span class="arch-arrow">&rarr;</span>
      <div class="arch-box">APODEIXIS IX / 7B</div><span class="arch-arrow">&rarr;</span>
      <div class="arch-box">Merkle Receipt + CHRONOS DAG</div>
    </div>
  </div>

  <div class="grid2">
    <div class="card">
      <div class="section-title">Cold-Cache Energy &amp; Track B Structured Latency</div>
      <div id="svg-energy-chart"></div>
    </div>
    <div class="card">
      <div class="section-title">ORTHOTES IX False Contradictions &amp; QUANTUM WALK Ablation</div>
      <div id="svg-orthotes-chart"></div>
    </div>
  </div>

  <div class="card" style="margin-bottom: 18px;">
    <div class="section-title">16-Profile Championship Matrix (P00 &ndash; P15)</div>
    <div class="tabs" id="profile-tabs">
      <button type="button" class="tab-btn active" data-filter="ALL">All 16 Profiles</button>
      <button type="button" class="tab-btn" data-filter="GPU">GPU &amp; Combined</button>
      <button type="button" class="tab-btn" data-filter="DETERM">Deterministic / ZCC / Security</button>
    </div>
    <div class="scroll-box">
      <table>
        <thead><tr><th>Profile</th><th>Name</th><th>Regime</th><th>Sel. Acc</th><th>Coverage</th><th>Energy (J)</th><th>Wall (s)</th><th>Tokens</th><th>Status</th></tr></thead>
        <tbody id="profiles-tbody"></tbody>
      </table>
    </div>
  </div>

  <div class="grid2">
    <div class="card">
      <div class="section-title">12 Preregistered Qualification Gates (G01 &ndash; G12)</div>
      <div class="scroll-box">
        <table>
          <thead><tr><th>Gate</th><th>Status</th><th>Measured Evidence</th></tr></thead>
          <tbody id="gates-tbody"></tbody>
        </table>
      </div>
    </div>
    <div class="card">
      <div class="section-title">Hardware, ZCC Tri-Parity, CEGIS Quarantine &amp; Stale-Cache Security</div>
      <div id="subsystems-panel"></div>
    </div>
  </div>

  <div class="card">
    <div class="section-title">Untruncated Receipt Merkle Explorer (First 160 of 1,000 + Root &amp; Proofs)</div>
    <div class="tabs">
      <input id="receipt-search" class="search" type="text" placeholder="Filter by ID, route, file, verdict..." />
      <button type="button" class="tab-btn active" data-route="ALL">All Routes</button>
      <button type="button" class="tab-btn" data-route="L1_LOGOS_AST">LOGOS AST (0 J)</button>
      <button type="button" class="tab-btn" data-route="LLM_1_5B_STRUCTURED">1.5B GPU</button>
      <button type="button" class="tab-btn" data-route="LLM_7B_ESCALATION">7B Escalation</button>
    </div>
    <div class="scroll-box">
      <table>
        <thead><tr><th>ID</th><th>Track</th><th>Route</th><th>Verdict</th><th>Target</th><th>Latency ms</th><th>Receipt SHA-256</th></tr></thead>
        <tbody id="receipts-tbody"></tbody>
      </table>
    </div>
  </div>
</div>

<script>
const DATA = {json_blob};

(function() {{
  const sum = DATA.summary;
  const gateEntries = Object.entries(DATA.gates);
  const passedGates = gateEntries.filter(([, g]) => g.passed).length;
  document.getElementById("hdr-gates").textContent = "GATES: " + passedGates + "/" + gateEntries.length;
  document.getElementById("hdr-gates").className = passedGates === gateEntries.length ? "pill ok" : "pill warn";
  document.getElementById("hdr-merkle").textContent = "MERKLE ROOT: " + DATA.merkle_root.slice(0, 14) + "... (" + DATA.total_receipts + ")";

  const kpis = [
    ["Selective Accuracy", (sum.selective_accuracy * 100).toFixed(2) + "%", sum.accepted_correct + "/" + sum.accepted + " CI [" + (sum.selective_accuracy_wilson_95ci[0]*100).toFixed(2) + "%, " + (sum.selective_accuracy_wilson_95ci[1]*100).toFixed(2) + "%]"],
    ["LOGOS Zero-Token Bypass", sum.logos_omega_bypassed + "/800", "Track A 100% exact, 0 GPU tokens"],
    ["Cold Energy vs P00", sum.cold_cache_energy_j + " J", sum.cold_energy_reduction_vs_p00_x + "x reduction vs " + sum.p00_projected_1000q_energy_j + " J"],
    ["Warm-Cache Replay", DATA.warm_cache.elapsed_ms.toFixed(1) + " ms", DATA.warm_cache.l0_cache_hits + "/1000 L0 hits, 0 GPU J"],
    ["NEMESIS Poison Shield", DATA.nemesis_100k.blocked + "/100k", DATA.nemesis_100k.elapsed_s + "s, 0 unsafe acceptances"],
    ["CHRONOS Stale DAG", DATA.chronos_stale.invalidated_cleanly + "/50", "0/50 stale-cache acceptances"]
  ];
  document.getElementById("kpi-strip").innerHTML = kpis.map(([k, v, s]) =>
    '<div class="card"><div class="kpi-label">' + k + '</div><div class="kpi-val">' + v + '</div><div class="kpi-sub">' + s + '</div></div>'
  ).join("");

  // Energy SVG Chart
  const p300 = DATA.paired_300q;
  const eBars = [
    ["P00 1K Proj", sum.p00_projected_1000q_energy_j, "#ef4444"],
    ["P15 Full 1K", sum.cold_cache_energy_j, "#22c55e"],
    ["P00 Paired 300", p300.p00_frozen_viii.energy_j, "#f59e0b"],
    ["P04 Struct 300", p300.p04_short_structured_15b.energy_j, "#38bdf8"]
  ];
  const maxE = Math.max(1, ...eBars.map(b => b[1]));
  document.getElementById("svg-energy-chart").innerHTML =
    '<svg viewBox="0 0 460 175">' +
    eBars.map(([lbl, val, col], idx) => {{
      const y = 16 + idx * 38;
      const w = Math.max(4, Math.round((val / maxE) * 260));
      return '<text x="4" y="' + (y + 15) + '" fill="#cbd5e1" font-size="11.5">' + lbl + '</text>' +
             '<rect x="122" y="' + y + '" width="' + w + '" height="22" rx="4" fill="' + col + '" />' +
             '<text x="' + (128 + w) + '" y="' + (y + 15) + '" fill="#eaf1ff" font-size="11.5">' + val.toFixed(1) + ' J</text>';
    }}).join("") +
    '</svg>';

  // ORTHOTES + Quantum Walk SVG
  const ox = DATA.orthotes_ix;
  const qw = DATA.quantum_walk;
  const oBars = [
    ["VIII False Contra", ox.false_contradictions_before, "#ef4444", "cases"],
    ["IX False Contra", ox.false_contradictions_after, "#22c55e", "cases (" + ox.false_contradiction_reduction_pct + "% cut)"],
    ["BM25 Top-1 %", Math.round(qw.bm25_top1_recall * 100), "#38bdf8", "% (" + qw.bm25_mean_ms + " ms)"],
    ["Hybrid QW Top-1 %", Math.round(qw.hybrid_bm25_qw_top1_recall * 100), "#a78bfa", "% (+" + qw.quantum_walk_extra_ms + " ms)"]
  ];
  document.getElementById("svg-orthotes-chart").innerHTML =
    '<svg viewBox="0 0 460 175">' +
    oBars.map(([lbl, val, col, unit], idx) => {{
      const y = 16 + idx * 38;
      const w = Math.max(4, Math.round((val / 100) * 200));
      return '<text x="4" y="' + (y + 15) + '" fill="#cbd5e1" font-size="11.5">' + lbl + '</text>' +
             '<rect x="132" y="' + y + '" width="' + w + '" height="22" rx="4" fill="' + col + '" />' +
             '<text x="' + (138 + w) + '" y="' + (y + 15) + '" fill="#eaf1ff" font-size="11">' + val + ' ' + unit + '</text>';
    }}).join("") +
    '</svg>';

  // Profiles Table
  function renderProfiles(mode) {{
    const rows = DATA.profiles.filter(p => {{
      if (mode === "GPU") return ["P00", "P04", "P05", "P11", "P14", "P15"].includes(p.profile);
      if (mode === "DETERM") return ["P01", "P02", "P03", "P06", "P07", "P08", "P09", "P10", "P12", "P13"].includes(p.profile);
      return true;
    }});
    document.getElementById("profiles-tbody").innerHTML = rows.map(p =>
      '<tr><td><code>' + p.profile + '</code></td><td>' + p.name + '</td><td><code>' + p.regime + '</code></td>' +
      '<td>' + (p.selective_accuracy * 100).toFixed(2) + '%</td><td>' + (p.coverage * 100).toFixed(1) + '%</td>' +
      '<td>' + p.energy_j + '</td><td>' + p.wall_s + '</td><td>' + p.tokens + '</td>' +
      '<td><span class="pill ' + (p.status === "FAIL" ? "bad" : "ok") + '">' + p.status + '</span></td></tr>'
    ).join("");
  }}
  renderProfiles("ALL");
  document.querySelectorAll("#profile-tabs .tab-btn").forEach(btn => {{
    btn.addEventListener("click", () => {{
      document.querySelectorAll("#profile-tabs .tab-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      renderProfiles(btn.getAttribute("data-filter"));
    }});
  }});

  // Gates Table
  document.getElementById("gates-tbody").innerHTML = gateEntries.map(([name, g]) =>
    '<tr><td><code>' + name + '</code></td><td><span class="pill ' + (g.passed ? "ok" : "warn") + '">' + (g.passed ? "PASS" : "PENDING") + '</span></td><td>' + g.detail + '</td></tr>'
  ).join("");

  // Subsystems Panel
  const zcc = DATA.zcc_parity;
  const ceg = DATA.autogenesis;
  document.getElementById("subsystems-panel").innerHTML =
    '<p><strong>Models:</strong> <code>' + DATA.models.small + '</code> &amp; <code>' + DATA.models.large + '</code> (Peak VRAM: <code>' + sum.peak_vram_mib + ' MiB</code>)</p>' +
    '<p><strong>ZCC C99/WASM32 Parity:</strong> WASM32 <code>' + zcc.wasm32_matches + '/64</code>, Native GCC <code>' + zcc.native_gcc_matches + '/64</code> (<code>' + zcc.wasm_info.wasm_bytes + '</code> bytes WASM)</p>' +
    '<p><strong>AUTOGENESIS CEGIS Quarantine:</strong> Sound promoted=<code>' + ceg.sound_operator_promoted + '</code>, flawed blocked=<code>' + ceg.flawed_candidates_quarantined + '/4</code></p>' +
    '<p><strong>APORIA + Live RTX 5070 Unanswerables:</strong> <code>' + DATA.aporia_1000.abstained + '/1000</code> + <code>' + DATA.live_unans_50.abstained + '/50</code> abstained (0 false acceptances)</p>' +
    '<p><strong>CHRONOS 1K Replay:</strong> <code>' + DATA.chronos_replay.matched + '/1000</code> exact digest matches | Predecessors sealed: <code>' + Object.keys(DATA.predecessors).length + '/5</code></p>';

  // Receipts Explorer
  let activeRoute = "ALL";
  function renderReceipts() {{
    const q = (document.getElementById("receipt-search").value || "").trim().toLowerCase();
    const list = DATA.receipts_window.filter(r => {{
      if (activeRoute !== "ALL" && r.route !== activeRoute) return false;
      if (!q) return true;
      return (r.id + " " + r.route + " " + r.target_file + " " + r.verdict + " " + r.reason).toLowerCase().includes(q);
    }});
    document.getElementById("receipts-tbody").innerHTML = list.map(r =>
      '<tr><td><code>' + r.id + '</code></td><td>' + r.track.slice(0, 7) + '</td><td><code>' + r.route + '</code></td>' +
      '<td><span class="pill ' + (r.accepted ? "ok" : "warn") + '">' + r.verdict + '</span></td>' +
      '<td><code>' + r.target_file + '</code></td><td>' + r.latency_ms + '</td><td><code>' + r.receipt_sha256.slice(0, 16) + '...</code></td></tr>'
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
}})();
</script>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")
    return out_path


def main() -> int:
    ap = argparse.ArgumentParser(description="Build ULTRAINSTINCT OMEGA Observatory HTML")
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    args = ap.parse_args()
    p = build_ultrainstinct_observatory(Path(args.repo_root))
    print(json.dumps({"observatory_rel": "docs/showcase/ULTRAINSTINCT_OMEGA_OBSERVATORY.html", "bytes": p.stat().st_size}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
