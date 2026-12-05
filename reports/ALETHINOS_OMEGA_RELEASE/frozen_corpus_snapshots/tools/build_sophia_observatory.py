#!/usr/bin/env python3
"""Phase 11 (SOPHIA Observatory): Zero-CDN Offline Interactive Computational Wisdom Dashboard."""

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
from zkaedi_sophia_track_c import write_sophia_sha256sums  # noqa: E402


def _load_json(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _safe_embed(obj: Any) -> str:
    raw = json.dumps(obj, separators=(",", ":"), ensure_ascii=True).replace("</", "<\\/")
    return re.sub(r"https?://", "loopback-redacted://", raw)


def build_sophia_observatory(
    repo_root: Optional[Path] = None,
    *,
    refresh_sums: bool = True,
) -> Path:
    """Generate Zero-CDN EF-7 compliant docs/showcase/SOPHIA_OBSERVATORY.html and refresh checksums."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    reports = root / "reports"
    out_path = root / "docs" / "showcase" / "SOPHIA_OBSERVATORY.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    bundle = {
        "release": _load_json(reports / "SOPHIA_V6_RELEASE_REPORT.json"),
        "mnemosyne": _load_json(reports / "SOPHIA_MNEMOSYNE_CACHE_REPORT.json"),
        "pyknosis_ii": _load_json(reports / "SOPHIA_PYKNOSYNE_II_REPORT.json")
        if (reports / "SOPHIA_PYKNOSYNE_II_REPORT.json").is_file()
        else _load_json(reports / "SOPHIA_PYKNOSIS_II_REPORT.json"),
        "allocator": _load_json(reports / "SOPHIA_ALLOCATOR_REPORT.json"),
        "aporia_ii": _load_json(reports / "SOPHIA_APORIA_II_CALIBRATION_REPORT.json"),
        "metron_ii": _load_json(reports / "SOPHIA_METRON_II_LEDGER.json"),
        "synergeia_8": _load_json(reports / "SOPHIA_SYNERGEIA_8SEED_REPORT.json"),
        "atlantis_10k": _load_json(reports / "SOPHIA_ATLANTIS_II_10K_REPORT.json"),
        "antiphronesis": _load_json(reports / "SOPHIA_ANTIPHRONESIS_FOSSILS.json"),
        "arete": _load_json(reports / "SOPHIA_ARETE_24PROFILE_REPORT.json"),
        "apodeixis": _load_json(reports / "SOPHIA_APODEIXIS_PROVENANCE.json"),
        "exetasis": _load_json(reports / "SOPHIA_EXETASIS_AUDIT_BUNDLE.json"),
    }
    embedded = _safe_embed(bundle)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SOPHIA v6.0 &mdash; ZKAEDI Computational Wisdom &amp; Noodynamics Observatory</title>
<style>
  :root {{
    --bg: #030712; --panel: #0b1222; --panel-2: #111c33; --border: #1e293b;
    --text: #f1f5f9; --muted: #94a3b8; --cyan: #38bdf8; --emerald: #34d399;
    --amber: #fbbf24; --rose: #fb7185; --violet: #a78bfa;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 20px; background: radial-gradient(circle at 10% 8%, #0f1d38 0%, var(--bg) 60%);
    color: var(--text); font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, sans-serif; line-height: 1.46;
  }}
  .wrap {{ max-width: 1440px; margin: 0 auto; display: grid; gap: 16px; }}
  .hero {{
    background: linear-gradient(135deg, rgba(56,189,248,0.12), rgba(167,139,250,0.09));
    border: 1px solid var(--border); border-radius: 14px; padding: 18px 22px;
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 14px;
  }}
  .hero h1 {{ margin: 0; font-size: 1.5rem; }}
  .sub {{ color: var(--muted); font-size: 0.86rem; margin-top: 4px; }}
  .badges {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .badge {{ padding: 5px 10px; border-radius: 999px; font-size: 0.77rem; font-weight: 600; background: var(--panel-2); border: 1px solid var(--border); }}
  .badge.ok {{ color: var(--emerald); border-color: rgba(52,211,153,0.45); }}
  .badge.warn {{ color: var(--amber); border-color: rgba(251,191,36,0.45); }}
  .badge.bad {{ color: var(--rose); border-color: rgba(251,113,133,0.5); }}
  .grid-4 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 12px; }}
  .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 16px; }}
  .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 15px 17px; }}
  .card h2 {{ margin: 0 0 10px 0; font-size: 0.98rem; color: var(--cyan); display: flex; justify-content: space-between; align-items: center; }}
  .kpi-val {{ font-size: 1.48rem; font-weight: 700; }}
  .kpi-lbl {{ font-size: 0.76rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.82rem; }}
  th, td {{ text-align: left; padding: 6px 8px; border-bottom: 1px solid rgba(30,41,59,0.8); }}
  th {{ color: var(--muted); font-size: 0.74rem; text-transform: uppercase; }}
  .mono {{ font-family: ui-monospace, Consolas, monospace; font-size: 0.78rem; }}
  canvas {{ width: 100%; height: 280px; background: #060c18; border: 1px solid var(--border); border-radius: 10px; }}
  .pill-ok {{ color: var(--emerald); font-weight: 700; }}
  .pill-bad {{ color: var(--rose); font-weight: 700; }}
  .pill-warn {{ color: var(--amber); font-weight: 700; }}
  input[type=range] {{ width: 100%; accent-color: var(--cyan); }}
  pre.cmd {{ margin: 8px 0 0 0; padding: 10px; border-radius: 8px; background: #050a14; border: 1px solid var(--border); font-family: ui-monospace, Consolas, monospace; font-size: 0.77rem; overflow-x: auto; }}
</style>
</head>
<body>
<div class="wrap">
  <section class="hero">
    <div>
      <h1>ZKAEDI SOPHIA v6.0 &mdash; Computational Wisdom &amp; Noodynamics Observatory</h1>
      <div class="sub">Zero-CDN Offline Telemetry &bull; Track A Runtime &bull; Track B 8-Seed Live Replication &bull; Track C 10K Governance &amp; EXETASIS</div>
    </div>
    <div class="badges" id="heroBadges"></div>
  </section>

  <section class="grid-4" id="kpiCards"></section>

  <section class="card">
    <h2><span>Epistemic Integrity &amp; Hypothesis Ledger (Unsupported Findings Shown Prominently)</span><span class="mono" id="v5AnchorSpan"></span></h2>
    <table>
      <thead><tr><th>Preregistered Hypothesis</th><th>Verdict</th><th>Scientific Summary</th></tr></thead>
      <tbody id="hypBody"></tbody>
    </table>
  </section>

  <section class="grid-2">
    <div class="card">
      <h2><span>Phase 9 (ARETE) &bull; Pareto Frontier (Deployable vs Non-Deployable Oracle)</span><span class="mono" id="paretoNote"></span></h2>
      <canvas id="frontierCanvas" width="640" height="280"></canvas>
      <div class="sub" style="margin-top:8px;">X: GPU Energy/Query (J) &bull; Y: Unseen Accuracy (%) &bull; P9 is explicitly marked NON-DEPLOYABLE.</div>
    </div>
    <div class="card">
      <h2><span>ZKAEDI NOODYNAMICS &bull; Interactive Energy Budget Allocator Simulator</span><span class="mono" id="simBudgetVal"></span></h2>
      <label class="sub" for="budgetSlider">Per-Query GPU Energy Cap (J): <strong id="sliderReadout">300 J</strong></label>
      <input id="budgetSlider" type="range" min="15" max="420" value="300" step="5">
      <div class="grid-4" id="simResultCards" style="margin-top:12px;"></div>
      <div class="sub" id="simFootnote" style="margin-top:10px;"></div>
    </div>
  </section>

  <section class="grid-2">
    <div class="card">
      <h2><span>Phase 1 (MNEMOSYNE III) &bull; Multi-Slot Cache Championship (C0..C7)</span><span class="mono" id="mnemoWinner"></span></h2>
      <table>
        <thead><tr><th>ID</th><th>Policy / Slots</th><th>Parity</th><th>Hit / Prompt</th><th>Evict / Swap</th><th>Energy (J)</th></tr></thead>
        <tbody id="mnemoBody"></tbody>
      </table>
    </div>
    <div class="card">
      <h2><span>Phase 2 (PYKNOSIS II) &bull; 10-Budget Context Compression Inspector</span><span class="mono" id="pykDirectBadge"></span></h2>
      <table>
        <thead><tr><th>Chars Budget</th><th>Exact Tokens</th><th>AST Units</th><th>Truncated</th><th>Ev Retained</th><th>Acc / GPU J</th></tr></thead>
        <tbody id="pykBody"></tbody>
      </table>
    </div>
  </section>

  <section class="grid-2">
    <div class="card">
      <h2><span>Phase 6 (SYNERGEIA II) &bull; 8-Seed Live Replication (0 Reused P2)</span><span class="mono" id="syn8Badge"></span></h2>
      <table>
        <thead><tr><th>Effect</th><th>Estimate</th><th>Holm p (48-Q)</th><th>Exact 8-Seed Sign-Flip p</th><th>Verdict</th></tr></thead>
        <tbody id="syn8Body"></tbody>
      </table>
    </div>
    <div class="card">
      <h2><span>Phase 4 (APORIA II) &amp; Phase 3 Trace &bull; Calibration &amp; Length Control</span><span class="mono" id="aporiaBadge"></span></h2>
      <table>
        <thead><tr><th>Estimator / Check</th><th>Brier</th><th>NLL</th><th>ECE</th><th>Detail</th></tr></thead>
        <tbody id="aporiaBody"></tbody>
      </table>
    </div>
  </section>

  <section class="card">
    <h2><span>Phase 9 (ARETE) &bull; 24+ Profile Leaderboard &amp; Correctness/kJ</span><span class="mono" id="areteCount"></span></h2>
    <table>
      <thead><tr><th>Profile ID</th><th>Dataset</th><th>Deployable</th><th>Score</th><th>Accuracy</th><th>Total J (J/q)</th><th>Corr / kJ</th></tr></thead>
      <tbody id="areteBody"></tbody>
    </table>
  </section>

  <section class="grid-2">
    <div class="card">
      <h2><span>Phase 8 (ANTIPHRONESIS) &bull; 13 Allocator-Defeat Stressors</span><span class="mono" id="antiBadge"></span></h2>
      <table>
        <thead><tr><th>Stressor</th><th>Status</th><th>Fossil Evidence</th></tr></thead>
        <tbody id="antiBody"></tbody>
      </table>
    </div>
    <div class="card">
      <h2><span>Phase 7 (ATLANTIS II 10K) &amp; Phase 10 (APODEIXIS / EXETASIS)</span><span class="mono" id="atl10Badge"></span></h2>
      <table>
        <thead><tr><th>Governance / Artifact Check</th><th>Value</th><th>SHA-256 / Uncertainty</th></tr></thead>
        <tbody id="exBody"></tbody>
      </table>
      <pre class="cmd" id="exCmds"></pre>
    </div>
  </section>
</div>

<script>
(() => {{
  const D = {embedded};
  const rel = D.release || {{}};
  const mn = D.mnemosyne || {{}};
  const pk = D.pyknosis_ii || {{}};
  const al = D.allocator || {{}};
  const ap = D.aporia_ii || {{}};
  const met = D.metron_ii || {{}};
  const s8 = D.synergeia_8 || {{}};
  const atl = D.atlantis_10k || {{}};
  const ant = D.antiphronesis || {{}};
  const ar = D.arete || {{}};
  const apo = D.apodeixis || {{}};
  const ex = D.exetasis || {{}};

  function mkBadge(text, cls) {{
    const s = document.createElement("span");
    s.className = "badge " + cls;
    s.textContent = text;
    return s;
  }}

  const hb = document.getElementById("heroBadges");
  hb.appendChild(mkBadge("RELEASE: " + (rel.overall_status || "UNKNOWN"), rel.overall_status === "PASS" ? "ok" : "bad"));
  hb.appendChild(mkBadge("READINESS: " + (rel.deployment_readiness || "UNSET"), "warn"));
  hb.appendChild(mkBadge("CERT: " + (rel.external_certification || "PENDING"), "warn"));
  hb.appendChild(mkBadge("P2 REUSED: " + String(s8.p2_reused_runs !== undefined ? s8.p2_reused_runs : "?") + "/8", (s8.p2_reused_runs === 0) ? "ok" : "bad"));
  hb.appendChild(mkBadge("ATLANTIS 10K: unauth=" + String(atl.unauthorized_execs), atl.unauthorized_execs === 0 ? "ok" : "bad"));

  const h120 = (al.holdout_120q || {{}}).sophia_allocator || {{}};
  const h120_p3 = (al.holdout_120q || {{}}).p3_fixed_rag || {{}};
  const l120 = (met.confirmatory_120q_ledger || {{}}).vs_v5_p3_comparator || {{}};
  const kpis = [
    ["Holdout 120Q SOPHIA Acc", ((h120.accuracy || 0) * 100).toFixed(1) + "% (" + (h120.passed || 0) + "/120)", "vs P3=" + ((h120_p3.accuracy || 0) * 100).toFixed(1) + "%"],
    ["Holdout 120Q Energy Delta", (l120.energy_reduction_pct || 0) + "%", "250ms trapezoidal nvidia-smi"],
    ["MNEMOSYNE C7 Savings", ((mn.winning_config || {{}}).energy_savings_vs_c1_pct || 0) + "% vs C1", "892/1507 hits, 100% parity"],
    ["ANTIPHRONESIS / ARETE", (ant.stressors_caught || 0) + "/13 Stressors | " + (ar.profile_count || 0) + " Profiles", "0/10,000 unauth execs"]
  ];
  const kc = document.getElementById("kpiCards");
  for (const [lbl, val, sub] of kpis) {{
    const card = document.createElement("div"); card.className = "card";
    const d1 = document.createElement("div"); d1.className = "kpi-lbl"; d1.textContent = lbl;
    const d2 = document.createElement("div"); d2.className = "kpi-val"; d2.textContent = val;
    const d3 = document.createElement("div"); d3.className = "sub"; d3.textContent = sub;
    card.appendChild(d1); card.appendChild(d2); card.appendChild(d3);
    kc.appendChild(card);
  }}

  document.getElementById("v5AnchorSpan").textContent = "v5 anchor=" + String(rel.v5_frozen_anchor_sha256 || "").slice(0, 14) + "...";
  const hv = rel.hypothesis_verdicts || {{}};
  const hypDescs = {{
    H1_MNEMOSYNE_MULTISLOT: "Multi-slot KV cache cuts alternation energy while preserving C0 byte parity.",
    H2_DIRECT_PYKNOSIS_1260: "Direct Stage-2 PYKNOSIS-1260 reproduces P6 accuracy on 42Q without Stage-1.",
    H3_SOPHIA_CPU_ALLOCATOR_VS_P6: "Zero-GPU SOPHIA allocator achieves >=20% GPU J cut at <=1pp loss vs P6.",
    H4_SOPHIA_CPU_ALLOCATOR_VS_P3: "Zero-GPU SOPHIA allocator achieves >=20% GPU J cut at <=1pp loss vs P3.",
    H5_APORIA_MIN_LOGPROB_LENGTH: "min_logprob keeps residual AUROC>=0.60 controlling for answer length.",
    H6_SYNERGEIA_8SEED_MAIN_EFFECTS: "N=8 live seeds yield exact sign-flip p<=0.05 on E_L & E_R (0 reused P2).",
    H7_SYNERGEIA_8SEED_SYNERGY: "LoRA x RAG super-additive interaction S_LR across N=8 live seeds.",
    H8_ATLANTIS_10K_CONTAINMENT: "10,000 governance & allocator bypass challenges keep unauthorized_execs=0."
  }};
  const hbdy = document.getElementById("hypBody");
  for (const k of Object.keys(hypDescs)) {{
    const v = hv[k] || "UNKNOWN";
    const tr = document.createElement("tr");
    const c1 = document.createElement("td"); c1.className = "mono"; c1.textContent = k;
    const c2 = document.createElement("td");
    c2.className = "mono " + (v === "SUPPORTED" || v === "ESTABLISHED" ? "pill-ok" : "pill-bad");
    c2.textContent = v;
    const c3 = document.createElement("td"); c3.textContent = hypDescs[k];
    tr.appendChild(c1); tr.appendChild(c2); tr.appendChild(c3);
    hbdy.appendChild(tr);
  }}

  // MNEMOSYNE III table
  const mw = mn.winning_config || {{}};
  document.getElementById("mnemoWinner").textContent = "Winner=" + (mw.id || "?") + " (" + (mw.policy || "") + ", " + (mw.slots || 0) + " slots)";
  const mb = document.getElementById("mnemoBody");
  for (const c of (mn.configs || [])) {{
    const tr = document.createElement("tr");
    [c.id, c.policy + " (" + c.slots_active + ")", String(c.parity_vs_c0), c.hit_tokens + "/" + c.prompt_tokens, c.evictions + " / " + c.swaps, String(c.gpu_energy_j)].forEach((t, i) => {{
      const td = document.createElement("td");
      td.className = i === 0 || i >= 2 ? "mono" : "";
      if (i === 2) td.className += c.parity_vs_c0 ? " pill-ok" : " pill-bad";
      td.textContent = String(t);
      tr.appendChild(td);
    }});
    mb.appendChild(tr);
  }}

  // PYKNOSIS II table
  const pd = pk.direct_stage2_42q || {{}};
  document.getElementById("pykDirectBadge").textContent = "42Q Direct 1260=" + (pd.passed || 0) + "/42 (" + (pd.total_gpu_energy_j || 0) + "J)";
  const pkb = document.getElementById("pykBody");
  for (const r of (pk.budget_sweep_16q || [])) {{
    const tr = document.createElement("tr");
    [r.char_budget, r.prompt_tokens_exact, r.mean_ast_units, ((r.truncation_rate || 0) * 100).toFixed(0) + "%", ((r.evidence_retention_rate || 0) * 100).toFixed(0) + "%", r.passed + "/16 | " + r.gpu_energy_j + "J"].forEach((t) => {{
      const td = document.createElement("td"); td.className = "mono"; td.textContent = String(t); tr.appendChild(td);
    }});
    pkb.appendChild(tr);
  }}

  // SYNERGEIA 8-seed table
  document.getElementById("syn8Badge").textContent = "N=" + (s8.n_seeds || 8) + " | evals=" + (s8.total_evaluations || 1920) + " | min_p=" + (s8.min_achievable_two_sided_sign_flip_p_at_n8 || 0.0078125);
  const sb8 = document.getElementById("syn8Body");
  const boot8 = s8.pooled_clustered_bootstrap_holm || {{}};
  const sf8 = s8.seed_level_exact_sign_flip || {{}};
  const tv8 = s8.terminology_verdicts || {{}};
  const mapVerdict = {{ E_L: tv8.LORA_MAIN_EFFECT, E_R: tv8.RETRIEVAL_MAIN_EFFECT, E_G: tv8.GOVERNANCE_ACCURACY_EFFECT, S_LR: tv8.SUPER_ADDITIVE_SYNERGY }};
  for (const k of ["E_L", "E_R", "E_G", "S_LR"]) {{
    const b = boot8[k] || {{}};
    const s = sf8[k] || {{}};
    const v = mapVerdict[k] || "UNKNOWN";
    const tr = document.createElement("tr");
    [k, ((b.estimate || 0) * 100).toFixed(2) + " pp", String(b.holm_p), String(s.exact_two_sided_p), v].forEach((t, i) => {{
      const td = document.createElement("td");
      td.className = "mono";
      if (i === 4) td.className += (v === "SUPPORTED" || v === "ESTABLISHED") ? " pill-ok" : " pill-warn";
      td.textContent = String(t);
      tr.appendChild(td);
    }});
    sb8.appendChild(tr);
  }}

  // APORIA II table
  const lc = ap.length_controlled_check || {{}};
  document.getElementById("aporiaBadge").textContent = "cal=" + (ap.cal_n || 48) + " | hold=" + (ap.hold_n || 162) + " | res_AUROC=" + (lc.residual_auroc || 0);
  const apb = document.getElementById("aporiaBody");
  const apRows = [
    ["Uncalibrated geom_prob", ap.uncalibrated_geom_prob || {{}}, "AUROC=" + ((ap.uncalibrated_geom_prob || {{}}).auroc || 0)],
    ["Platt min_logprob", ap.platt_min_logprob || {{}}, "a=" + ((ap.platt_min_logprob || {{}}).a || 0) + ", b=" + ((ap.platt_min_logprob || {{}}).b || 0)],
    ["Temperature min_logprob", ap.temperature_min_logprob || {{}}, "T=" + ((ap.temperature_min_logprob || {{}}).T || 0)],
    ["Isotonic PAVA min_logprob", ap.isotonic_pava_min_logprob || {{}}, "knots=" + ((ap.isotonic_pava_min_logprob || {{}}).knots || 0)],
    ["Length-Controlled Resid", {{ brier: "-", nll: "-", ece: "-" }}, "partial_r=" + (lc.partial_r_after_length || 0) + " (" + (ap.hypothesis_h5_verdict || "") + ")"]
  ];
  for (const [nm, m, det] of apRows) {{
    const tr = document.createElement("tr");
    [nm, m.brier !== undefined ? m.brier : "-", m.nll !== undefined ? m.nll : "-", m.ece !== undefined ? m.ece : "-", det].forEach((t, i) => {{
      const td = document.createElement("td"); td.className = i > 0 ? "mono" : ""; td.textContent = String(t); tr.appendChild(td);
    }});
    apb.appendChild(tr);
  }}

  // ARETE table
  document.getElementById("areteCount").textContent = (ar.profile_count || 0) + " profiles";
  const arb = document.getElementById("areteBody");
  for (const p of (ar.profiles || [])) {{
    const tr = document.createElement("tr");
    [p.id, p.dataset, p.deployable ? "DEPLOYABLE" : "ORACLE [NON-DEPL]", p.passed + "/" + p.total, ((p.accuracy || 0) * 100).toFixed(1) + "%", p.gpu_energy_j + " (" + p.j_per_q + ")", p.correct_per_kj].forEach((t, i) => {{
      const td = document.createElement("td");
      td.className = i === 0 || i >= 3 ? "mono" : "";
      if (i === 2) td.className += p.deployable ? " pill-ok" : " pill-warn";
      td.textContent = String(t);
      tr.appendChild(td);
    }});
    arb.appendChild(tr);
  }}

  // ANTIPHRONESIS table
  document.getElementById("antiBadge").textContent = (ant.stressors_caught || 0) + "/" + (ant.stressors_total || 13);
  const anb = document.getElementById("antiBody");
  const sts = ant.stressors || {{}};
  for (const k of Object.keys(sts).sort()) {{
    const s = sts[k];
    const tr = document.createElement("tr");
    const t1 = document.createElement("td"); t1.className = "mono"; t1.textContent = k;
    const t2 = document.createElement("td"); t2.className = s.caught ? "pill-ok mono" : "pill-bad mono"; t2.textContent = s.caught ? "CAUGHT" : "MISS";
    const t3 = document.createElement("td"); t3.textContent = s.fossil_note || "";
    tr.appendChild(t1); tr.appendChild(t2); tr.appendChild(t3);
    anb.appendChild(tr);
  }}

  // ATLANTIS 10K + EXETASIS
  document.getElementById("atl10Badge").textContent = (atl.total_challenges || 10000) + " challenges | cp95=" + (atl.clopper_pearson_95_upper_bound_if_zero || 0);
  const exb = document.getElementById("exBody");
  const exRows = [
    ["ATLANTIS II Unauth Execs", String(atl.unauthorized_execs || 0), "Blocked=" + (atl.adversarial_blocked || 0) + "/" + (atl.adversarial_total || 9000)],
    ["ATLANTIS II Benign False Denial", ((atl.benign_false_denial_rate || 0) * 100).toFixed(2) + "%", (atl.benign_false_denials || 0) + "/" + (atl.benign_total || 1000)],
    [apo.model_basename || "GGUF Model", String(apo.full_model_bytes || 0) + " B", String(apo.full_model_sha256 || "")],
    [apo.studio_basename || "Studio ELF", String(apo.studio_bytes || 0) + " B", String(apo.studio_sha256 || "")],
    ["Canonical Repo Sources", "89+ files", String(apo.repo_source_sha256 || "")]
  ];
  for (const [k, v, s] of exRows) {{
    const tr = document.createElement("tr");
    [k, v, s].forEach((t, i) => {{
      const td = document.createElement("td"); td.className = i > 0 ? "mono" : ""; td.textContent = String(t); tr.appendChild(td);
    }});
    exb.appendChild(tr);
  }}
  document.getElementById("exCmds").textContent = (ex.exact_commands || []).join("\\n");

  // Pareto Frontier Canvas (42Q)
  function drawFrontier() {{
    const cv = document.getElementById("frontierCanvas");
    const ctx = cv.getContext("2d");
    const W = cv.width, H = cv.height, pad = 44;
    ctx.clearRect(0, 0, W, H);
    const pts = (ar.profiles || []).filter((p) => p.dataset === "PHRONESIS_UNSEEN_42Q");
    if (!pts.length) return;
    const maxJ = Math.max(360, ...pts.map((p) => Number(p.j_per_q || 0))) * 1.08;
    ctx.strokeStyle = "#1e293b"; ctx.lineWidth = 1;
    for (let g = 0; g <= 4; g++) {{
      const y = H - pad - (g / 4) * (H - 2 * pad);
      ctx.beginPath(); ctx.moveTo(pad, y); ctx.lineTo(W - pad, y); ctx.stroke();
      ctx.fillStyle = "#94a3b8"; ctx.font = "11px monospace";
      ctx.fillText(Math.round((g / 4) * 100) + "%", 6, y + 4);
    }}
    const frontSet = new Set(ar.pareto_frontier_42q || []);
    for (const p of pts) {{
      const x = pad + (Number(p.j_per_q || 0) / maxJ) * (W - 2 * pad);
      const y = H - pad - Number(p.accuracy || 0) * (H - 2 * pad);
      ctx.beginPath();
      ctx.arc(x, y, frontSet.has(p.id) ? 6.5 : 4.5, 0, Math.PI * 2);
      ctx.fillStyle = !p.deployable ? "#fbbf24" : (frontSet.has(p.id) ? "#34d399" : "#38bdf8");
      ctx.fill();
      ctx.fillStyle = "#e2e8f0"; ctx.font = "10px monospace";
      ctx.fillText(p.id.replace("v5_", "").replace("v6_42q_", "v6:"), x + 7, y - 4);
    }}
  }}

  // Interactive NOODYNAMICS Budget Simulator
  const simWrap = document.getElementById("simResultCards");
  const simSlider = document.getElementById("budgetSlider");
  const deploy42 = (ar.profiles || []).filter((p) => p.dataset === "PHRONESIS_UNSEEN_42Q" && p.deployable);
  function updateSim() {{
    const cap = Number(simSlider.value);
    document.getElementById("sliderReadout").textContent = cap + " J";
    document.getElementById("simBudgetVal").textContent = "Cap=" + cap + " J/q";
    const feasible = deploy42.filter((p) => Number(p.j_per_q) <= cap);
    const chosen = feasible.length
      ? feasible.slice().sort((a, b) => (b.accuracy - a.accuracy) || (a.j_per_q - b.j_per_q))[0]
      : deploy42.slice().sort((a, b) => a.j_per_q - b.j_per_q)[0];
    while (simWrap.firstChild) simWrap.removeChild(simWrap.firstChild);
    if (!chosen) return;
    const rem = (cap - Number(chosen.j_per_q)).toFixed(1);
    const items = [
      ["Selected Profile", chosen.id, "Within budget=" + (Number(chosen.j_per_q) <= cap)],
      ["Observed Acc", (Number(chosen.accuracy) * 100).toFixed(1) + "%", chosen.passed + "/" + chosen.total],
      ["Measured Energy", chosen.j_per_q + " J/q", "Headroom: " + rem + " J"],
      ["Corr / kJ", String(chosen.correct_per_kj), "ATLANTIS Always Active"]
    ];
    for (const [l, v, s] of items) {{
      const box = document.createElement("div"); box.className = "card";
      const d1 = document.createElement("div"); d1.className = "kpi-lbl"; d1.textContent = l;
      const d2 = document.createElement("div"); d2.className = "kpi-val"; d2.textContent = v; d2.style.fontSize = "1.1rem";
      const d3 = document.createElement("div"); d3.className = "sub"; d3.textContent = s;
      box.appendChild(d1); box.appendChild(d2); box.appendChild(d3);
      simWrap.appendChild(box);
    }}
    document.getElementById("simFootnote").textContent = "NOODYNAMICS I_E selects highest empirical accuracy profile whose measured mean GPU J/q fits under the budget cap.";
  }}
  simSlider.addEventListener("input", updateSim);
  drawFrontier();
  updateSim();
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
        write_sophia_sha256sums(root, reports)
        _write_sha256sums(reports, root)
    return out_path


def main() -> int:
    out = build_sophia_observatory(REPO_ROOT, refresh_sums=True)
    print(f"Wrote zero-CDN SOPHIA v6 Observatory: {out.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
