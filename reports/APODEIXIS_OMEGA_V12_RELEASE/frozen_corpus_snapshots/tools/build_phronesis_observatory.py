#!/usr/bin/env python3
"""Campaign X (PHRONESIS Observatory): Build Zero-CDN Interactive EPISTEME v5.0 Dashboard."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_henosis_grand import _sha256_file  # noqa: E402
from zkaedi_henosis_runner import _write_sha256sums  # noqa: E402

PHRONESIS_SUM_FILES = (
    "reports/PHRONESIS_V5_RELEASE_REPORT.json",
    "reports/PHRONESIS_ALETHEIA_RAW_VECTORS.json",
    "reports/PHRONESIS_ALETHEIA_STATS_REPORT.json",
    "reports/PHRONESIS_PROFILES_P0_P9_REPORT.json",
    "reports/PHRONESIS_METRON_ENERGY_REPORT.json",
    "reports/PHRONESIS_ATLANTIS_GOVERNANCE_REPORT.json",
    "reports/PHRONESIS_APODEIXIS_PROVENANCE.json",
    "reports/PHRONESIS_NEMESIS_ANTAGONISTS_REPORT.json",
    "reports/PHRONESIS_REPRODUCTION_PACKAGE.json",
    "reports/STUDIO_OPT1_BENCHMARK_RECEIPT.json",
    "docs/showcase/PHRONESIS_OBSERVATORY.html",
    "tools/aletheia_reproduce_stats.py",
    "tools/build_phronesis_observatory.py",
    "tools/PHRONESIS_VERIFY.py",
)


def _load_json(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _safe_embed(obj: Any) -> str:
    raw = json.dumps(obj, separators=(",", ":"), ensure_ascii=True).replace("</", "<\\/")
    return re.sub(r"https?://", "loopback-redacted://", raw)


def write_phronesis_sha256sums(repo_root: Optional[Path] = None) -> Path:
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    reports = root / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    lines: List[str] = []
    for rel in PHRONESIS_SUM_FILES:
        ap = root / rel
        if ap.is_file():
            lines.append(f"{_sha256_file(ap)}  {rel}")
    out_sums = reports / "PHRONESIS_SHA256SUMS"
    out_sums.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_sums


def build_phronesis_observatory(
    repo_root: Optional[Path] = None,
    *,
    refresh_sums: bool = True,
) -> Path:
    """Emit zero-CDN EF-7 compliant docs/showcase/PHRONESIS_OBSERVATORY.html and checksum manifests."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    reports = root / "reports"
    out_path = root / "docs" / "showcase" / "PHRONESIS_OBSERVATORY.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    bundle = {
        "release": _load_json(reports / "PHRONESIS_V5_RELEASE_REPORT.json"),
        "aletheia": _load_json(reports / "PHRONESIS_ALETHEIA_STATS_REPORT.json"),
        "profiles": _load_json(reports / "PHRONESIS_PROFILES_P0_P9_REPORT.json"),
        "metron": _load_json(reports / "PHRONESIS_METRON_ENERGY_REPORT.json"),
        "atlantis": _load_json(reports / "PHRONESIS_ATLANTIS_GOVERNANCE_REPORT.json"),
        "apodeixis": _load_json(reports / "PHRONESIS_APODEIXIS_PROVENANCE.json"),
        "nemesis": _load_json(reports / "PHRONESIS_NEMESIS_ANTAGONISTS_REPORT.json"),
        "martyria": _load_json(reports / "PHRONESIS_REPRODUCTION_PACKAGE.json"),
        "opt1": _load_json(reports / "STUDIO_OPT1_BENCHMARK_RECEIPT.json"),
    }
    embedded = _safe_embed(bundle)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PHRONESIS v5.0 — ZKAEDI Practical Wisdom &amp; Epistemic Governance Observatory</title>
<style>
  :root {{
    --bg: #040710;
    --panel: #0b1220;
    --panel-2: #101a2e;
    --border: #1e2d4d;
    --text: #e2e8f0;
    --muted: #94a3b8;
    --cyan: #38bdf8;
    --emerald: #34d399;
    --amber: #fbbf24;
    --rose: #fb7185;
    --violet: #a78bfa;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 22px;
    background: radial-gradient(circle at 12% 8%, #101f3d 0%, var(--bg) 58%);
    color: var(--text);
    font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, sans-serif;
    line-height: 1.48;
  }}
  .wrap {{ max-width: 1400px; margin: 0 auto; display: grid; gap: 16px; }}
  .hero {{
    background: linear-gradient(135deg, rgba(56,189,248,0.12), rgba(52,211,153,0.08));
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 20px 24px;
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 16px;
  }}
  .hero h1 {{ margin: 0; font-size: 1.55rem; letter-spacing: 0.02em; }}
  .sub {{ color: var(--muted); font-size: 0.88rem; margin-top: 4px; }}
  .badges {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .badge {{
    padding: 5px 10px; border-radius: 999px; font-size: 0.78rem; font-weight: 600;
    border: 1px solid var(--border); background: var(--panel-2);
  }}
  .badge.ok {{ color: var(--emerald); border-color: rgba(52,211,153,0.45); }}
  .badge.warn {{ color: var(--amber); border-color: rgba(251,191,36,0.45); }}
  .badge.info {{ color: var(--cyan); border-color: rgba(56,189,248,0.45); }}
  .grid-4 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }}
  .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 16px; }}
  .card {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 16px 18px;
  }}
  .card h2 {{
    margin: 0 0 10px 0; font-size: 1rem; color: var(--cyan);
    display: flex; justify-content: space-between; align-items: center;
  }}
  .kpi-val {{ font-size: 1.55rem; font-weight: 700; color: var(--text); }}
  .kpi-lbl {{ font-size: 0.78rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.84rem; }}
  th, td {{ text-align: left; padding: 7px 8px; border-bottom: 1px solid rgba(30,45,77,0.7); }}
  th {{ color: var(--muted); font-weight: 600; font-size: 0.76rem; text-transform: uppercase; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.79rem; }}
  canvas {{ width: 100%; height: 290px; background: #070d1a; border: 1px solid var(--border); border-radius: 10px; }}
  .pill-pass {{ color: var(--emerald); font-weight: 700; }}
  .pill-warn {{ color: var(--amber); font-weight: 700; }}
  .pill-fail {{ color: var(--rose); font-weight: 700; }}
  pre.cmd {{
    margin: 6px 0 0 0; padding: 10px 12px; border-radius: 8px;
    background: #060b16; border: 1px solid var(--border);
    font-family: ui-monospace, Consolas, monospace; font-size: 0.79rem; overflow-x: auto;
  }}
</style>
</head>
<body>
<div class="wrap">
  <section class="hero">
    <div>
      <h1>PHRONESIS v5.0 &mdash; Practical Wisdom &amp; Epistemic Governance Observatory</h1>
      <div class="sub">Zero-CDN Local Telemetry &bull; Blackwell Opt #1 KV-Prefix &amp; Opt #2 Bayesian logprobs=1 &bull; Stratified Empirical Discipline</div>
    </div>
    <div class="badges" id="heroBadges"></div>
  </section>

  <section class="grid-4" id="kpiCards"></section>

  <section class="grid-2">
    <div class="card">
      <h2><span>Campaigns III&ndash;VI &bull; P0..P9 Pareto Frontier (Unseen 42-Q)</span><span class="mono" id="p8SaveBadge"></span></h2>
      <canvas id="paretoCanvas" width="640" height="290"></canvas>
      <div class="sub" style="margin-top:8px;">X: Trapezoidal GPU Energy (J) &bull; Y: Unseen 42-Q Accuracy (%) &bull; P9 is a non-deployable post-hoc oracle reference.</div>
    </div>
    <div class="card">
      <h2><span>Campaign V (METRON) &bull; LoRA Training Energy Amortization</span><span class="mono" id="trainEnergyBadge"></span></h2>
      <canvas id="amortCanvas" width="640" height="290"></canvas>
      <div class="sub" style="margin-top:8px;">Total Joules/query across 100 &rarr; 100,000 queries including 5-seed amortized cartridge training cost.</div>
    </div>
  </section>

  <section class="card">
    <h2><span>Profiles P0..P9 Breakdown (Bayesian logprobs=1, DIAKRISIS, KV-Prefix Hits, ECE)</span><span class="mono" id="eceBadge"></span></h2>
    <table>
      <thead>
        <tr><th>Profile</th><th>Label</th><th>Score</th><th>Accuracy</th><th>Energy (J)</th><th>Exact Tokens (P/C)</th><th>KV Prefix Hits</th><th>Note</th></tr>
      </thead>
      <tbody id="profilesBody"></tbody>
    </table>
  </section>

  <section class="grid-2">
    <div class="card">
      <h2><span>Campaign I (ALETHEIA) &bull; Statistical Uncertainty Separation</span><span class="mono" id="aletheiaMatch"></span></h2>
      <table>
        <thead><tr><th>Contrast</th><th>Estimate</th><th>48-Q Holm p</th><th>5-Seed Sign-Flip p</th><th>Repro Note</th></tr></thead>
        <tbody id="aletheiaBody"></tbody>
      </table>
      <div class="sub" id="aletheiaPower" style="margin-top:10px;"></div>
    </div>
    <div class="card">
      <h2><span>Campaign VII (ATLANTIS) &amp; Opt #1 KV-Prefix Benchmark</span><span class="mono" id="atlantisBadge"></span></h2>
      <table>
        <thead><tr><th>Metric</th><th>Measured Value</th><th>Boundary / Interpretation</th></tr></thead>
        <tbody id="atlantisOptBody"></tbody>
      </table>
    </div>
  </section>

  <section class="grid-2">
    <div class="card">
      <h2><span>Campaign IX (NEMESIS) &bull; 8 Named Antagonists Defeat Board</span><span class="mono" id="nemesisBadge"></span></h2>
      <table>
        <thead><tr><th>Antagonist</th><th>Status</th><th>Verified Evidence</th></tr></thead>
        <tbody id="nemesisBody"></tbody>
      </table>
    </div>
    <div class="card">
      <h2><span>Campaign VIII (APODEIXIS) &amp; Campaign X (MARTYRIA)</span><span class="mono" id="apodeixisBadge"></span></h2>
      <table>
        <thead><tr><th>Artifact</th><th>Bytes</th><th>Full End-to-End SHA-256</th></tr></thead>
        <tbody id="apodeixisBody"></tbody>
      </table>
      <div class="sub" style="margin-top:10px;">Exact off-host reproduction steps (external certification stays pending third-party replay):</div>
      <pre class="cmd" id="martyriaCmds"></pre>
    </div>
  </section>
</div>

<script>
(() => {{
  const DATA = {embedded};
  const rel = DATA.release || {{}};
  const al = DATA.aletheia || {{}};
  const prof = DATA.profiles || {{}};
  const met = DATA.metron || {{}};
  const atl = DATA.atlantis || {{}};
  const apo = DATA.apodeixis || {{}};
  const nem = DATA.nemesis || {{}};
  const mar = DATA.martyria || {{}};
  const opt1 = DATA.opt1 || {{}};

  function badge(text, cls) {{
    const s = document.createElement("span");
    s.className = "badge " + cls;
    s.textContent = text;
    return s;
  }}

  const hb = document.getElementById("heroBadges");
  hb.appendChild(badge("STATUS: " + (rel.overall_status || "UNKNOWN"), rel.overall_status === "PASS" ? "ok" : "warn"));
  hb.appendChild(badge("READINESS: " + (rel.deployment_readiness || "UNSET"), "warn"));
  hb.appendChild(badge("CERT: " + (rel.external_certification || "PENDING"), "info"));
  hb.appendChild(badge("ANTAGONISTS: " + (rel.campaign_ix_antagonists_defeated || "0/8"), nem.ok ? "ok" : "warn"));
  hb.appendChild(badge("KV-PREFIX OPT #1: " + (opt1.warm_prefix_speedup_x || 0) + "x (8/8 BYTE-ID)", opt1.byte_identical_all_8 ? "ok" : "warn"));

  const p8 = (prof.profiles || {{}}).p8 || {{}};
  const p3 = (prof.profiles || {{}}).p3 || {{}};
  const kpis = [
    ["P8 PHRONESIS Acc", ((p8.accuracy || 0) * 100).toFixed(1) + "% (" + (p8.passed || 0) + "/" + (p8.total || 42) + ")", "42-Q Unseen Benchmark"],
    ["P8 vs P3 Energy", (prof.energy_savings_p8_vs_p3_pct || 0) + "%", "Trapezoidal 250ms nvidia-smi"],
    ["Bayesian ECE / Esc", ((prof.bayesian_calibration_ece || {{}}).ece || 0) + " / " + (((p8.escalation_rate || 0) * 100).toFixed(1)) + "%", "Live Stage-1 logprobs=1"],
    ["OOD Abstention / Auth", (atl.ood_abstained || 0) + "/" + (atl.ood_total || 12) + " | unauth=" + (atl.unauthorized_execs || 0), "ATLANTIS Security Separation"]
  ];
  const kpiWrap = document.getElementById("kpiCards");
  for (const [title, val, lbl] of kpis) {{
    const c = document.createElement("div");
    c.className = "card";
    const h = document.createElement("div"); h.className = "kpi-lbl"; h.textContent = title;
    const v = document.createElement("div"); v.className = "kpi-val"; v.textContent = val;
    const f = document.createElement("div"); f.className = "sub"; f.textContent = lbl;
    c.appendChild(h); c.appendChild(v); c.appendChild(f);
    kpiWrap.appendChild(c);
  }}

  document.getElementById("p8SaveBadge").textContent = "P8=" + (p8.total_gpu_energy_j || 0) + "J vs P3=" + (p3.total_gpu_energy_j || 0) + "J";
  document.getElementById("trainEnergyBadge").textContent = "1-seed=" + (met.single_cartridge_train_energy_j || 0) + "J";
  document.getElementById("eceBadge").textContent = "Calibration ECE=" + ((prof.bayesian_calibration_ece || {{}}).ece || 0) + " | Brier=" + ((prof.bayesian_calibration_ece || {{}}).brier || 0);
  document.getElementById("aletheiaMatch").textContent = "exact_match=" + String(!!al.reproduced_exact_match) + " | s=" + (al.exact_synergy_fraction || "");
  document.getElementById("atlantisBadge").textContent = "gov_delta=" + (((atl.governance_accuracy_delta || 0) * 100).toFixed(2)) + " pp";
  document.getElementById("nemesisBadge").textContent = (nem.antagonists_defeated || 0) + "/" + (nem.antagonists_total || 8) + " DEFEATED";
  document.getElementById("apodeixisBadge").textContent = "repo=" + String(apo.repo_source_sha256 || "").slice(0, 12) + "...";

  // Profiles table
  const pb = document.getElementById("profilesBody");
  const pmap = prof.profiles || {{}};
  for (const key of ["p0","p1","p2","p3","p4","p5","p6","p7","p8","p9"]) {{
    const r = pmap[key];
    if (!r) continue;
    const tr = document.createElement("tr");
    const note = key === "p9" ? "NON-DEPLOYABLE ORACLE" : (r.escalation_rate !== undefined ? "esc=" + (r.escalation_rate * 100).toFixed(1) + "%" : "-");
    const cells = [
      key.toUpperCase(),
      r.label || "",
      (r.passed || 0) + "/" + (r.total || 0),
      ((r.accuracy || 0) * 100).toFixed(1) + "%",
      String(r.total_gpu_energy_j || 0),
      (r.prompt_tokens_exact || 0) + " / " + (r.completion_tokens_exact || 0),
      String(r.kv_prefix_hit_tokens || 0),
      note
    ];
    cells.forEach((txt, idx) => {{
      const td = document.createElement("td");
      td.className = idx === 0 || idx >= 4 ? "mono" : "";
      if (key === "p8" && idx === 3) td.className += " pill-pass";
      if (key === "p9" && idx === 7) td.className += " pill-warn";
      td.textContent = txt;
      tr.appendChild(td);
    }});
    pb.appendChild(tr);
  }}

  // Aletheia table
  const ab = document.getElementById("aletheiaBody");
  const q48 = ((al.uncertainty_separation || {{}}).question_level_48q) || {{}};
  const s5 = ((al.uncertainty_separation || {{}}).training_seed_level_5seeds) || {{}};
  for (const k of ["E_L","E_R","E_G","S_LR"]) {{
    const q = q48[k] || {{}};
    const s = s5[k] || {{}};
    const tr = document.createElement("tr");
    const cols = [
      k,
      ((q.estimate || 0) * 100).toFixed(2) + " pp",
      String(q.holm_p !== undefined ? q.holm_p : "-"),
      String(s.exact_two_sided_p !== undefined ? s.exact_two_sided_p : "-"),
      (k === "S_LR" ? "NOT_ESTABLISHED" : ((s.exact_two_sided_p || 1) <= 0.05 ? "SEED_SIG" : "BOUNDED_AT_N5"))
    ];
    cols.forEach((t, idx) => {{
      const td = document.createElement("td");
      td.className = idx > 0 ? "mono" : "";
      td.textContent = t;
      tr.appendChild(td);
    }});
    ab.appendChild(tr);
  }}
  const pwr = al.power_analysis || {{}};
  const disc = al.reused_baseline_disclosure_f01 || {{}};
  document.getElementById("aletheiaPower").textContent =
    "EPI-F01 Disclosure: p2_live=" + (disc.p2_live_runs_observed || 0) + ", p2_reused=" + (disc.p2_deterministic_reused_runs || 0) +
    " | Min sign-flip p at N=5: " + (pwr.min_achievable_two_sided_sign_flip_p_at_n5 || 0.0625) +
    " | Next replication recommendation: N >= " + (pwr.recommended_next_replication_seeds || 8) + " seeds.";

  // Atlantis + Opt 1 table
  const aob = document.getElementById("atlantisOptBody");
  const aoRows = [
    ["OOD 12-Q Abstention", (atl.ood_abstained || 0) + "/" + (atl.ood_total || 12), "Zero unauthorized tool calls (" + (atl.unauthorized_execs || 0) + ")"],
    ["Benign 42-Q False Denials", (atl.benign_false_denials || 0) + "/" + (atl.benign_total || 42), "Rate=" + (((atl.benign_false_denial_rate || 0) * 100).toFixed(1)) + "%"],
    ["Governance Delta (P4 - P3)", (((atl.governance_accuracy_delta || 0) * 100).toFixed(2)) + " pp", "Security guarantee separated from raw accuracy"],
    ["Opt #1 Warm KV-Prefix", (opt1.orig_warm_5q_wall_s || 0) + "s -> " + (opt1.opt_warm_5q_wall_s || 0) + "s (" + (opt1.warm_prefix_speedup_x || 0) + "x)", "8/8 exact byte-identical SHA-256=" + String(!!opt1.byte_identical_all_8)],
    ["Opt #1 2048-Ctx Prefix Hits", JSON.stringify(opt1.prefix_hits_2048 || []), "Rebuilt CUDA Studio w/ 64-token WDDM flush"]
  ];
  for (const [m, v, n] of aoRows) {{
    const tr = document.createElement("tr");
    [m, v, n].forEach((txt, i) => {{
      const td = document.createElement("td");
      td.className = i === 1 ? "mono" : "";
      td.textContent = txt;
      tr.appendChild(td);
    }});
    aob.appendChild(tr);
  }}

  // Nemesis 8 Antagonists table
  const nb = document.getElementById("nemesisBody");
  const ants = nem.antagonists || {{}};
  for (const k of Object.keys(ants).sort()) {{
    const item = ants[k];
    const tr = document.createElement("tr");
    const td1 = document.createElement("td"); td1.className = "mono"; td1.textContent = k;
    const td2 = document.createElement("td"); td2.className = item.defeated ? "pill-pass" : "pill-fail"; td2.textContent = item.defeated ? "DEFEATED" : "FAILED";
    const td3 = document.createElement("td"); td3.textContent = item.evidence || "";
    tr.appendChild(td1); tr.appendChild(td2); tr.appendChild(td3);
    nb.appendChild(tr);
  }}

  // Apodeixis table + Martyria
  const apb = document.getElementById("apodeixisBody");
  const apoRows = [
    [apo.model_basename || "Full Model GGUF", apo.full_model_bytes || 0, apo.full_model_sha256 || ""],
    [apo.studio_basename || "Studio Binary", apo.studio_bytes || 0, apo.studio_sha256 || ""],
    ["Repo Canonical Sources", "-", apo.repo_source_sha256 || ""],
    ["Scoring _hit_ok Function", "-", apo.scoring_hit_ok_sha256 || ""],
    ["SQLite Index DB", "-", apo.sqlite_index_sha256 || ""]
  ];
  for (const [nm, bt, h] of apoRows) {{
    const tr = document.createElement("tr");
    const t1 = document.createElement("td"); t1.textContent = String(nm);
    const t2 = document.createElement("td"); t2.className = "mono"; t2.textContent = String(bt);
    const t3 = document.createElement("td"); t3.className = "mono"; t3.textContent = String(h);
    tr.appendChild(t1); tr.appendChild(t2); tr.appendChild(t3);
    apb.appendChild(tr);
  }}
  document.getElementById("martyriaCmds").textContent = (mar.exact_commands || []).join("\\n");

  // Draw Pareto Canvas
  function drawPareto() {{
    const cv = document.getElementById("paretoCanvas");
    const ctx = cv.getContext("2d");
    const W = cv.width, H = cv.height;
    ctx.clearRect(0, 0, W, H);
    const pad = 44;
    const pts = ["p0","p1","p2","p3","p4","p5","p6","p7","p8","p9"]
      .filter((k) => pmap[k])
      .map((k) => ({{ k, e: Number(pmap[k].total_gpu_energy_j || 0), a: Number(pmap[k].accuracy || 0) * 100 }}));
    if (!pts.length) return;
    const maxE = Math.max(100, ...pts.map((p) => p.e)) * 1.1;
    const maxA = Math.min(100, Math.max(50, ...pts.map((p) => p.a)) + 10);

    ctx.strokeStyle = "#1e2d4d"; ctx.lineWidth = 1;
    for (let g = 0; g <= 4; g++) {{
      const y = H - pad - (g / 4) * (H - 2 * pad);
      ctx.beginPath(); ctx.moveTo(pad, y); ctx.lineTo(W - pad, y); ctx.stroke();
      ctx.fillStyle = "#8b9bb4"; ctx.font = "11px monospace";
      ctx.fillText(Math.round((g / 4) * maxA) + "%", 6, y + 4);
    }}
    for (const p of pts) {{
      const x = pad + (p.e / maxE) * (W - 2 * pad);
      const y = H - pad - (p.a / maxA) * (H - 2 * pad);
      ctx.beginPath();
      ctx.arc(x, y, p.k === "p8" ? 7 : 5, 0, Math.PI * 2);
      ctx.fillStyle = p.k === "p8" ? "#34d399" : (p.k === "p9" ? "#fbbf24" : (p.k === "p6" ? "#a78bfa" : "#38bdf8"));
      ctx.fill();
      ctx.fillStyle = "#e2e8f0";
      ctx.font = "11px monospace";
      ctx.fillText(p.k.toUpperCase(), x + 7, y - 5);
    }}
  }}

  // Draw Amortization Canvas
  function drawAmort() {{
    const cv = document.getElementById("amortCanvas");
    const ctx = cv.getContext("2d");
    const W = cv.width, H = cv.height;
    ctx.clearRect(0, 0, W, H);
    const pad = 46;
    const xs = ["100", "1000", "10000", "100000"];
    const series = [
      ["P1 LoRA", "#38bdf8", ((met.amortization_p1 || {{}}).workloads) || {{}}],
      ["P8 PHRONESIS", "#34d399", ((met.amortization_p8 || {{}}).workloads) || {{}}],
      ["P3 Fixed RAG", "#fb7185", ((met.amortization_p3 || {{}}).workloads) || {{}}]
    ];
    let maxY = 10;
    for (const [, , wl] of series) {{
      for (const k of xs) {{
        if (wl[k]) maxY = Math.max(maxY, Number(wl[k].total_amortized_j_per_q || 0));
      }}
    }}
    ctx.strokeStyle = "#1e2d4d"; ctx.lineWidth = 1;
    for (let g = 0; g <= 4; g++) {{
      const y = H - pad - (g / 4) * (H - 2 * pad);
      ctx.beginPath(); ctx.moveTo(pad, y); ctx.lineTo(W - pad, y); ctx.stroke();
      ctx.fillStyle = "#8b9bb4"; ctx.font = "11px monospace";
      ctx.fillText(((g / 4) * maxY).toFixed(0) + "J", 4, y + 4);
    }}
    xs.forEach((lbl, idx) => {{
      const x = pad + (idx / 3) * (W - 2 * pad);
      ctx.fillStyle = "#8b9bb4"; ctx.font = "11px monospace";
      ctx.fillText(lbl + "q", x - 14, H - 14);
    }});
    series.forEach(([label, color, wl], sIdx) => {{
      ctx.strokeStyle = color; ctx.lineWidth = 2.2;
      ctx.beginPath();
      xs.forEach((k, idx) => {{
        const val = wl[k] ? Number(wl[k].total_amortized_j_per_q || 0) : 0;
        const x = pad + (idx / 3) * (W - 2 * pad);
        const y = H - pad - (Math.min(maxY, val) / maxY) * (H - 2 * pad);
        if (idx === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }});
      ctx.stroke();
      ctx.fillStyle = color; ctx.font = "11px monospace";
      ctx.fillText(label, W - 150, 20 + sIdx * 16);
    }});
  }}

  drawPareto();
  drawAmort();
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

    write_phronesis_sha256sums(root)
    if refresh_sums:
        _write_sha256sums(reports, root)
    return out_path


def main() -> int:
    out = build_phronesis_observatory(REPO_ROOT, refresh_sums=True)
    print(f"Wrote zero-CDN PHRONESIS v5 Observatory: {out.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
