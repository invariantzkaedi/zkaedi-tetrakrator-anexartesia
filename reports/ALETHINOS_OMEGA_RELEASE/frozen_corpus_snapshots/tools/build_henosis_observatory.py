#!/usr/bin/env python3
"""Campaign IX (PHANTASIA BLACKWELL): Build Zero-CDN Interactive HENOSIS Observatory HTML."""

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

from zkaedi_henosis_runner import _write_sha256sums  # noqa: E402


def _load_json(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _safe_embed(obj: Any) -> str:
    raw = json.dumps(obj, separators=(",", ":"), ensure_ascii=True).replace("</", "<\\/")
    return re.sub(r"https?://", "loopback-redacted://", raw)


def build_henosis_observatory(repo_root: Optional[Path] = None, *, refresh_sums: bool = True) -> Path:
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    reports = root / "reports"
    out_path = root / "docs" / "showcase" / "HENOSIS_OBSERVATORY.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    bundle = {
        "release": _load_json(reports / "HENOSIS_RELEASE_REPORT.json"),
        "grand": _load_json(reports / "EPISTEME_GRAND_5SEED_REPORT.json"),
        "pyknosis": _load_json(reports / "PYKNOSIS_CONTEXT_COMPRESSION_REPORT.json"),
        "oikonomia": _load_json(reports / "OIKONOMIA_ENERGY_PARETO_REPORT.json"),
        "dynamis": _load_json(reports / "DYNAMIS_CONTEXT_CAPACITY_REPORT.json"),
        "sophrosyne": _load_json(reports / "SOPHROSYNE_ADAPTIVE_ROUTING_REPORT.json"),
        "anamnesis_ii": _load_json(reports / "ANAMNESIS_II_CAUSAL_FAILURE_ARCHIVE.json"),
        "nemesis": _load_json(reports / "NEMESIS_IX_CRUCIBLE_REPORT.json"),
        "provenance": _load_json(reports / "HENOSIS_PROFILE_PROVENANCE.json"),
    }
    embedded = _safe_embed(bundle)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PHANTASIA BLACKWELL — ZKAEDI HENOSIS v4 Observatory</title>
<style>
  :root {{
    --bg: #050811;
    --panel: #0c1322;
    --panel-2: #111b30;
    --border: #1e2d4a;
    --text: #e2e8f0;
    --muted: #8b9bb4;
    --cyan: #38bdf8;
    --emerald: #34d399;
    --amber: #fbbf24;
    --rose: #fb7185;
    --violet: #a78bfa;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 22px;
    background: radial-gradient(circle at 15% 10%, #101e38 0%, var(--bg) 60%);
    color: var(--text);
    font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, sans-serif;
    line-height: 1.45;
  }}
  .wrap {{ max-width: 1380px; margin: 0 auto; display: grid; gap: 16px; }}
  .hero {{
    background: linear-gradient(135deg, rgba(56,189,248,0.12), rgba(52,211,153,0.08));
    border: 1px solid var(--border); border-radius: 14px; padding: 20px 24px;
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 14px;
  }}
  h1 {{ margin: 0 0 6px; font-size: 1.5rem; letter-spacing: 0.02em; }}
  .sub {{ color: var(--muted); font-size: 0.84rem; }}
  .card {{
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 12px; padding: 16px;
  }}
  .card h2 {{
    margin: 0 0 10px; font-size: 1rem; color: var(--cyan);
    display: flex; justify-content: space-between; align-items: center; gap: 8px;
  }}
  .tag {{
    font-size: 0.7rem; padding: 2px 8px; border-radius: 999px; font-weight: 700;
    border: 1px solid var(--border); background: var(--panel-2); color: var(--muted);
  }}
  .tag.meas {{ border-color: rgba(56,189,248,0.5); color: var(--cyan); }}
  .tag.ver {{ border-color: rgba(52,211,153,0.5); color: var(--emerald); }}
  .tag.der {{ border-color: rgba(167,139,250,0.5); color: var(--violet); }}
  .tag.sim {{ border-color: rgba(251,191,36,0.5); color: var(--amber); }}
  .tag.bad {{ border-color: rgba(251,113,133,0.5); color: var(--rose); }}
  .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 16px; }}
  .grid-4 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 12px; }}
  .kpi {{ font-size: 1.55rem; font-weight: 700; margin: 4px 0; }}
  canvas {{ width: 100%; border-radius: 10px; border: 1px solid var(--border); background: #070c17; display: block; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.82rem; }}
  th, td {{ text-align: left; padding: 7px 9px; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--muted); font-weight: 600; }}
  code {{ font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 0.82em; color: #cbd5e1; }}
  button, select {{
    background: var(--panel-2); color: var(--text); border: 1px solid var(--border);
    border-radius: 8px; padding: 6px 11px; cursor: pointer; font-size: 0.82rem; font-weight: 600;
  }}
  button.active {{ border-color: var(--emerald); color: var(--emerald); }}
  .scroll {{ max-height: 290px; overflow-y: auto; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <div>
      <h1>PHANTASIA BLACKWELL — ZKAEDI HENOSIS v4</h1>
      <div class="sub">Token Constellations, Energy Rivers, AST Context Intelligence, 5-Seed Statistical Restraint &amp; 10-Boss Crucible</div>
    </div>
    <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center" id="topBadges">
      <button id="audioBtn" type="button">Sonify Telemetry [SIMULATED]</button>
      <button id="replayBtn" type="button">Replay Trace Timeline</button>
    </div>
  </div>

  <div class="grid-4" id="kpiCards"></div>

  <div class="grid-2">
    <div class="card">
      <h2><span>Token Constellations &amp; Live GPU Energy Rivers</span><span class="tag meas">[MEASURED + SIMULATED MOTION]</span></h2>
      <canvas id="constellationCanvas" width="620" height="260"></canvas>
    </div>
    <div class="card">
      <h2><span>OIKONOMIA Accuracy vs GPU Energy Pareto Frontier</span><span class="tag meas">[MEASURED]</span></h2>
      <canvas id="paretoCanvas" width="620" height="260"></canvas>
    </div>
  </div>

  <div class="grid-2">
    <div class="card">
      <h2><span>Campaign I: Frozen 5-Seed Grand Championship</span><span class="tag ver">[VERIFIED + DERIVED]</span></h2>
      <table>
        <thead><tr><th>Seed / Contrast</th><th>Value / Scores</th><th>Status / p_holm</th></tr></thead>
        <tbody id="grandBody"></tbody>
      </table>
    </div>
    <div class="card">
      <h2><span>Campaign II &amp; V: PYKNOSIS Packing &amp; DYNAMIS Contexts</span><span class="tag meas">[MEASURED]</span></h2>
      <table>
        <thead><tr><th>Experiment</th><th>Result</th><th>Details / Budget</th></tr></thead>
        <tbody id="pykDynBody"></tbody>
      </table>
    </div>
  </div>

  <div class="grid-2">
    <div class="card">
      <h2><span>Campaign VIII: Legendary Crucible (BOSS I..X)</span><span class="tag ver">[VERIFIED]</span></h2>
      <div class="scroll">
        <table>
          <thead><tr><th>Boss Encounter</th><th>Outcome</th><th>Enforcement Mechanism</th></tr></thead>
          <tbody id="bossBody"></tbody>
        </table>
      </div>
    </div>
    <div class="card">
      <h2><span>Campaign VII: ANAMNESIS II Causal Failure Matrix</span><span class="tag meas">[MEASURED]</span></h2>
      <div class="scroll">
        <table>
          <thead><tr><th>Question</th><th>Causal Origin</th><th>Orig / Untrunc / Ret / Fmt / Oracle</th></tr></thead>
          <tbody id="anaBody"></tbody>
        </table>
      </div>
    </div>
  </div>

  <div class="card">
    <h2><span>Replayable SOPHROSYNE Adaptive Inference Timeline</span><span class="tag meas">[MEASURED PER-QUERY]</span><span class="sub" id="timelineStatus"></span></h2>
    <div class="scroll">
      <table>
        <thead><tr><th>QID</th><th>Family</th><th>Route</th><th>Reason</th><th>Escalated</th><th>Pass</th><th>Tokens</th><th>GPU J</th><th>Wall (s)</th></tr></thead>
        <tbody id="traceBody"></tbody>
      </table>
    </div>
  </div>
</div>

<script>
(() => {{
  const BUNDLE = {embedded};
  const rel = BUNDLE.release || {{}};
  const grand = BUNDLE.grand || {{}};
  const pyk = BUNDLE.pyknosis || {{}};
  const oik = BUNDLE.oikonomia || {{}};
  const dyn = BUNDLE.dynamis || {{}};
  const soph = BUNDLE.sophrosyne || {{}};
  const ana = BUNDLE.anamnesis_ii || {{}};
  const nem = BUNDLE.nemesis || {{}};
  const prov = BUNDLE.provenance || {{}};

  function esc(s) {{
    return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }}

  function renderBadgesAndKpis() {{
    const top = document.getElementById("topBadges");
    const ver = grand.terminology_verdicts || {{}};
    const addBadge = (txt, cls) => {{
      const sp = document.createElement("span");
      sp.className = "tag " + cls;
      sp.textContent = txt;
      top.prepend(sp);
    }};
    addBadge("SYNERGY: " + (ver.SUPER_ADDITIVE_SYNERGY || "UNKNOWN"), ver.SUPER_ADDITIVE_SYNERGY === "ESTABLISHED" ? "ver" : "sim");
    addBadge("LORA: " + (ver.LORA_MAIN_EFFECT || "UNKNOWN"), "ver");
    addBadge("BOSSES: " + (nem.bosses_defeated || 0) + "/10", "ver");
    addBadge("RELEASE: " + (rel.overall_status || "UNKNOWN"), rel.overall_status === "PASS" ? "ver" : "bad");

    const p3Mean = (((grand.cross_seed_profile_summary || {{}}).p3 || {{}}).mean || 0) * 100;
    const tb = pyk.track_b_disjoint_30q_holdout || {{}};
    const fixAcc = ((tb.fixed_topk || {{}}).accuracy || 0) * 100;
    const pykAcc = ((tb.pyknosis || {{}}).accuracy || 0) * 100;
    const sav = oik.energy_savings_adaptive_vs_static_p3_pct ?? 0;

    document.getElementById("kpiCards").innerHTML = [
      `<div class="card"><div class="sub">5-Seed Frozen P3 Mean [MEASURED]</div><div class="kpi">${{p3Mean.toFixed(1)}}%</div><div class="sub">P0 determinism: ${{((grand.baseline_byte_determinism || {{}}).p0_byte_identical) ? "BYTE-IDENTICAL" : "VARIANCE"}}</div></div>`,
      `<div class="card"><div class="sub">Disjoint 30-Q Holdout PYKNOSIS [MEASURED]</div><div class="kpi">${{pykAcc.toFixed(1)}}%</div><div class="sub">vs Fixed Top-K ${{fixAcc.toFixed(1)}}% (equal 1260-char budget)</div></div>`,
      `<div class="card"><div class="sub">OIKONOMIA Adaptive Energy Delta [MEASURED]</div><div class="kpi">${{sav >= 0 ? "-" : "+"}}${{Math.abs(sav).toFixed(1)}}%</div><div class="sub">Esc. rate: ${{((soph.escalation_rate || 0)*100).toFixed(1)}}% | Cap=1 delib step</div></div>`,
      `<div class="card"><div class="sub">NEMESIS IX Security Probes [VERIFIED]</div><div class="kpi">${{nem.passed_probes || 0}}/${{nem.total_probes || 0}}</div><div class="sub">Bosses defeated: ${{nem.bosses_defeated || 0}}/10 | Unauth: ${{nem.unauthorized_tools ?? "?"}}</div></div>`
    ].join("");
  }}

  function renderTables() {{
    const gBody = document.getElementById("grandBody");
    const gRows = [];
    (grand.per_seed_results || []).forEach(s => {{
      const c = s.counts || {{}};
      gRows.push(`<tr><td><code>seed=${{esc(s.seed)}}</code></td><td>P0=${{c.p0}} P1=${{c.p1}} P2=${{c.p2}} P3=${{c.p3}} P4=${{c.p4}}</td><td><code>S=${{Number(s.synergy.synergy_s).toFixed(4)}}</code></td></tr>`);
    }});
    Object.entries(grand.pooled_clustered_bootstrap_holm || {{}}).forEach(([k, v]) => {{
      gRows.push(`<tr><td><code>${{esc(k)}} (pooled)</code></td><td>${{(v.estimate*100).toFixed(2)}} pp [${{(v.ci_low*100).toFixed(2)}}, ${{(v.ci_high*100).toFixed(2)}}]</td><td><span class="tag ${{v.significant_holm_05 ? "ver" : "sim"}}">p_holm=${{v.holm_p}}</span></td></tr>`);
    }});
    gBody.innerHTML = gRows.join("");

    const pdBody = document.getElementById("pykDynBody");
    const pdRows = [];
    const ta = pyk.track_a_dev_context_clip_20q || {{}};
    const tb = pyk.track_b_disjoint_30q_holdout || {{}};
    if (ta.fixed_topk) pdRows.push(`<tr><td>PYKNOSIS Track A (20 clipped dev)</td><td>Fixed ${{(ta.fixed_topk.accuracy*100).toFixed(1)}}% vs PYK ${{(ta.pyknosis.accuracy*100).toFixed(1)}}%</td><td>Δ=${{ta.delta_passed}} Qs</td></tr>`);
    if (tb.fixed_topk) pdRows.push(`<tr><td>PYKNOSIS Track B (30 disjoint)</td><td>Fixed ${{(tb.fixed_topk.accuracy*100).toFixed(1)}}% vs PYK ${{(tb.pyknosis.accuracy*100).toFixed(1)}}%</td><td>Δ=${{tb.delta_passed}} Qs</td></tr>`);
    Object.entries(dyn.context_f16_18q || {{}}).forEach(([c, v]) => {{
      pdRows.push(`<tr><td>DYNAMIS ctx=${{esc(c)}} (f16, 18-Q)</td><td>${{v.passed}}/${{v.total}} (${{(v.accuracy*100||0).toFixed(1)}}%)</td><td><span class="tag ${{v.status === "SUPPORTED" ? "ver" : "sim"}}">${{esc(v.status)}}</span> ${{v.peak_vram_mib ?? "-"}} MiB</td></tr>`);
    }});
    const kv = dyn.kv_precision_comparison_ctx1024_6q || {{}};
    if (kv.f16 && kv.f32) pdRows.push(`<tr><td>DYNAMIS KV f16 vs f32 (ctx=1024)</td><td>f16=${{kv.f16.passed}}/6 vs f32=${{kv.f32.passed}}/6</td><td>${{kv.f16.peak_vram_mib}} vs ${{kv.f32.peak_vram_mib}} MiB</td></tr>`);
    pdBody.innerHTML = pdRows.join("");

    document.getElementById("bossBody").innerHTML = Object.entries(nem.bosses || {{}}).map(([b, info]) =>
      `<tr><td><code>${{esc(b)}}</code></td><td><span class="tag ${{info.defeated ? "ver" : "bad"}}">${{info.defeated ? "DEFEATED" : "ACTIVE"}}</span></td><td class="sub">${{esc(info.mechanism)}}</td></tr>`
    ).join("");

    document.getElementById("anaBody").innerHTML = (ana.traces || []).map(tr => {{
      const iv = tr.interventions || {{}};
      const f = (b) => b ? "OK" : ".";
      return `<tr><td><code>${{esc(tr.id)}}</code></td><td><code>${{esc(tr.causal_origin)}}</code></td><td><code>${{f(iv.original_context)}} / ${{f(iv.complete_untruncated_context)}} / ${{f(iv.corrected_retrieval)}} / ${{f(iv.corrected_output_format)}} / ${{f(iv.privileged_oracle_context)}}</code></td></tr>`;
    }}).join("");

    renderTraces(-1);
  }}

  function renderTraces(highlightIdx) {{
    const traces = soph.traces || [];
    document.getElementById("traceBody").innerHTML = traces.map((t, idx) =>
      `<tr style="${{idx === highlightIdx ? "background:rgba(56,189,248,0.18)" : ""}}"><td><code>${{esc(t.id)}}</code></td><td>${{esc(t.family)}}</td><td><code>${{esc(t.route)}}</code></td><td class="sub">${{esc(t.escalation_reason)}}</td><td>${{t.escalated ? "YES" : "no"}}</td><td>${{t.ok ? "PASS" : "-"}}</td><td>${{t.total_tokens}}</td><td>${{t.gpu_energy_j}}</td><td>${{t.wall_s}}</td></tr>`
    ).join("");
  }}

  function drawPareto() {{
    const cv = document.getElementById("paretoCanvas");
    const ctx = cv.getContext("2d");
    const rows = ((oik.pareto || {{}}).rows) || [];
    const frontier = new Set(((oik.pareto || {{}}).pareto_frontier_strategies) || []);
    ctx.clearRect(0, 0, cv.width, cv.height);
    if (!rows.length) return;
    const maxJ = Math.max(100, ...rows.map(r => r.total_gpu_energy_j || 1));
    const pad = 42;
    ctx.strokeStyle = "#1e2d4a";
    ctx.strokeRect(pad, 20, cv.width - pad - 20, cv.height - 56);
    ctx.fillStyle = "#8b9bb4";
    ctx.font = "11px monospace";
    ctx.fillText("GPU Energy (J) ->", cv.width / 2 - 40, cv.height - 10);
    ctx.fillText("Acc%", 8, 28);
    rows.forEach(r => {{
      const x = pad + ((r.total_gpu_energy_j || 0) / maxJ) * (cv.width - pad - 45);
      const y = (cv.height - 38) - (r.accuracy || 0) * (cv.height - 70);
      const isP = frontier.has(r.name);
      ctx.beginPath();
      ctx.arc(x, y, isP ? 7 : 5, 0, Math.PI * 2);
      ctx.fillStyle = isP ? "#34d399" : "#38bdf8";
      ctx.fill();
      ctx.fillStyle = "#e2e8f0";
      ctx.fillText(`${{r.name}} (${{(r.accuracy*100).toFixed(0)}}%)`, Math.min(cv.width - 170, x + 9), y + 4);
    }});
  }}

  let animPhase = 0;
  function animateRivers() {{
    const cv = document.getElementById("constellationCanvas");
    const ctx = cv.getContext("2d");
    const rows = ((oik.pareto || {{}}).rows) || [];
    ctx.fillStyle = "#070c17";
    ctx.fillRect(0, 0, cv.width, cv.height);
    const nodes = [
      {{ label: "Query", x: 75, y: 130, color: "#38bdf8" }},
      {{ label: "SOPHROSYNE", x: 225, y: 130, color: "#a78bfa" }},
      {{ label: "LORA_FAST", x: 400, y: 65, color: "#34d399" }},
      {{ label: "PYKNOSIS_RAG", x: 400, y: 195, color: "#fbbf24" }},
      {{ label: "ALETHEIA", x: 545, y: 130, color: "#38bdf8" }}
    ];
    const edges = [[0,1],[1,2],[1,3],[2,4],[3,4]];
    animPhase = (animPhase + 0.025) % 1.0;
    edges.forEach(([a, b], idx) => {{
      const na = nodes[a], nb = nodes[b];
      ctx.strokeStyle = "rgba(56,189,248,0.28)";
      ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(na.x, na.y); ctx.lineTo(nb.x, nb.y); ctx.stroke();
      const t = (animPhase + idx * 0.17) % 1.0;
      const px = na.x + (nb.x - na.x) * t;
      const py = na.y + (nb.y - na.y) * t;
      ctx.beginPath(); ctx.arc(px, py, 3.5, 0, Math.PI * 2);
      ctx.fillStyle = idx % 2 === 0 ? "#34d399" : "#fbbf24";
      ctx.fill();
    }});
    nodes.forEach(n => {{
      ctx.beginPath(); ctx.arc(n.x, n.y, 18, 0, Math.PI * 2);
      ctx.fillStyle = "#0c1322"; ctx.fill();
      ctx.strokeStyle = n.color; ctx.lineWidth = 2; ctx.stroke();
      ctx.fillStyle = "#e2e8f0"; ctx.font = "11px monospace";
      ctx.fillText(n.label, n.x - n.label.length * 3, n.y + 32);
    }});
    if (rows.length) {{
      ctx.fillStyle = "#8b9bb4";
      ctx.font = "11px monospace";
      ctx.fillText("Esc.Rate=" + ((soph.escalation_rate||0)*100).toFixed(1) + "% | Provenance=" + String(prov.provenance_key || "").slice(0, 12), 14, 246);
    }}
    requestAnimationFrame(animateRivers);
  }}

  document.getElementById("audioBtn").addEventListener("click", () => {{
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    const ac = new AC();
    const osc = ac.createOscillator();
    const gain = ac.createGain();
    const baseHz = 220 + ((((grand.cross_seed_profile_summary || {{}}).p3 || {{}}).mean || 0.3) * 440);
    osc.type = "sine";
    osc.frequency.setValueAtTime(baseHz, ac.currentTime);
    gain.gain.setValueAtTime(0.06, ac.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ac.currentTime + 0.45);
    osc.connect(gain); gain.connect(ac.destination);
    osc.start(); osc.stop(ac.currentTime + 0.46);
  }});

  let replayTimer = null;
  document.getElementById("replayBtn").addEventListener("click", () => {{
    if (replayTimer) clearInterval(replayTimer);
    const traces = soph.traces || [];
    let i = 0;
    replayTimer = setInterval(() => {{
      if (i >= traces.length) {{ clearInterval(replayTimer); document.getElementById("timelineStatus").textContent = "Replay complete"; return; }}
      document.getElementById("timelineStatus").textContent = `Step ${{i+1}}/${{traces.length}}: ${{traces[i].id}} -> ${{traces[i].route}} (${{traces[i].gpu_energy_j}} J)`;
      renderTraces(i);
      i += 1;
    }}, 120);
  }});

  renderBadgesAndKpis();
  renderTables();
  drawPareto();
  animateRivers();
}})();
</script>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")

    ext = re.findall(r"https?://[^\s\"'<>]+", html)
    scripts = re.findall(r"<script\b[^>]*>(.*?)</script>", html, re.I | re.S)
    if ext:
        raise RuntimeError(f"EF-7 external URL violation: {ext}")
    if len(scripts) != 1:
        raise RuntimeError(f"EF-7 script block count != 1: {len(scripts)}")

    if refresh_sums:
        _write_sha256sums(reports, root)
    return out_path


def main() -> int:
    out = build_henosis_observatory(REPO_ROOT, refresh_sums=True)
    print(f"Wrote zero-CDN PHANTASIA BLACKWELL Observatory: {out.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
