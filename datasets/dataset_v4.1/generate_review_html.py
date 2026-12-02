#!/usr/bin/env python3
"""
Generate a 100% self-contained plain-English interactive HTML spot-check viewer:
  `/home/firefox/projects/agents-remember-system1/datasets/dataset_v4.1/review_controls.html`

Zero external network dependencies (opens directly via `file://...`).
Key upgrades over v4 viewer:
  1. Plain-English 3-bullet rubric banner right at the top explaining what `0`, `1`, and `-1` mean.
  2. Explicit 3-way verdict buttons on every card — NO ambiguous "Agree / Flip" buttons:
       - `Keep Separate (0)`       (DISTINCT_COEXISTS)
       - `Same Rule · Update (1)`  (SAME_GUARANTEE_TARGET)
       - `Too Fuzzy · Drop (-1)`   (AMBIGUOUS_DROP)
     with a clear `(current)` indicator on the dataset's existing label.
  3. Optional **Blind Mode** toggle (hides current label, AI rationale, and dissent notes
     until you record your own verdict — ideal for unbiased `Spot-Check 100` labeling).
  4. Priority tabs tailored for the `17 + 100` human spot-check gate:
       - `⚑ Seat Dissent (17)` (with live Majority vs DeepSeek scorecard!)
       - `🎲 Human Spot-Check (100)` (fixed seeded stratified queue with live agreement %)
       - `🆕 v4.1 Cross-ID & Audited Revisions`
       - `★ val_live (164)`
       - `📋 All Active`
       - `✂ Dropped (-1)`
       - `🛡 Exclusions Ledger (94)`
  5. Keyboard shortcuts (`0`, `1`, `X` drop, `J`/`K` next/prev, `B` blind mode),
     localStorage auto-save, and 1-click Export (`developer_controls_v41.json`).
"""

from __future__ import annotations

import json
from pathlib import Path

OUT_DIR = Path("/home/firefox/projects/agents-remember-system1/datasets/dataset_v4.1")


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>dataset_v4.1 — Human Spot-Check & Control Viewer</title>
<style>
  :root {
    --bg: #0f1218;
    --panel: #161b24;
    --panel2: #1c2330;
    --border: #2a3446;
    --text: #e6ecf5;
    --muted: #93a1b8;
    --pos: #10b981;
    --pos-bg: rgba(16, 185, 129, 0.14);
    --neg: #60a5fa;
    --neg-bg: rgba(96, 165, 250, 0.14);
    --drop: #f59e0b;
    --drop-bg: rgba(245, 158, 11, 0.15);
    --dissent: #f43f5e;
    --dissent-bg: rgba(244, 63, 94, 0.16);
    --del-bg: rgba(244, 63, 94, 0.25);
    --del-fg: #fecdd3;
    --add-bg: rgba(16, 185, 129, 0.24);
    --add-fg: #bbf7d0;
    --accent: #38bdf8;
    --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    --sans: system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif;
  }
  body.light {
    --bg: #f5f7fb;
    --panel: #ffffff;
    --panel2: #f0f4fa;
    --border: #d5deeb;
    --text: #141b29;
    --muted: #52627a;
    --pos: #047857;
    --pos-bg: rgba(16, 185, 129, 0.14);
    --neg: #1d4ed8;
    --neg-bg: rgba(37, 99, 235, 0.12);
    --drop: #b45309;
    --drop-bg: rgba(245, 158, 11, 0.16);
    --dissent: #be123c;
    --dissent-bg: rgba(225, 29, 72, 0.12);
    --del-bg: rgba(225, 29, 72, 0.16);
    --del-fg: #881337;
    --add-bg: rgba(16, 185, 129, 0.18);
    --add-fg: #064e3b;
    --accent: #0284c7;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    background: var(--bg);
    color: var(--text);
    font-family: var(--sans);
    font-size: 14px;
    line-height: 1.5;
  }
  header {
    position: sticky;
    top: 0;
    z-index: 30;
    background: var(--panel);
    border-bottom: 1px solid var(--border);
    padding: 12px 20px;
  }
  .header-top {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .title-wrap h1 {
    margin: 0;
    font-size: 17px;
    font-weight: 700;
    letter-spacing: -0.01em;
  }
  .subtitle {
    font-size: 12px;
    color: var(--muted);
    font-family: var(--mono);
  }
  .header-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }
  button, select, input {
    font-family: inherit;
    font-size: 13px;
    color: var(--text);
    background: var(--panel2);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 6px 10px;
  }
  button {
    cursor: pointer;
    font-weight: 600;
    transition: border-color 0.12s, background 0.12s, transform 0.06s;
  }
  button:hover { border-color: var(--accent); }
  button:active { transform: translateY(1px); }
  .btn-primary {
    background: var(--accent);
    color: #06131f;
    border-color: var(--accent);
  }
  .btn-primary:hover { filter: brightness(1.08); }
  .btn-blind-on {
    background: #7c3aed;
    color: #ffffff;
    border-color: #7c3aed;
  }

  .guide-banner {
    margin: 12px 20px 0;
    background: var(--panel);
    border: 1px solid var(--border);
    border-left: 4px solid var(--accent);
    border-radius: 8px;
    padding: 12px 16px;
  }
  .guide-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin-bottom: 8px;
  }
  .guide-head strong { font-size: 14px; }
  .guide-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 10px;
  }
  .guide-item {
    background: var(--panel2);
    border: 1px solid var(--border);
    border-radius: 7px;
    padding: 9px 11px;
    font-size: 13px;
  }
  .guide-item .g-tag {
    display: inline-block;
    font-weight: 700;
    font-size: 12px;
    padding: 2px 7px;
    border-radius: 999px;
    margin-bottom: 5px;
    font-family: var(--mono);
  }
  .g-sep { background: var(--neg-bg); color: var(--neg); border: 1px solid var(--neg); }
  .g-same { background: var(--pos-bg); color: var(--pos); border: 1px solid var(--pos); }
  .g-drop { background: var(--drop-bg); color: var(--drop); border: 1px solid var(--drop); }

  .kpi-row {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(165px, 1fr));
    gap: 8px;
    padding: 12px 20px 0;
  }
  .kpi {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 8px 12px;
  }
  .kpi .k-label { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
  .kpi .k-val { font-size: 15.5px; font-weight: 700; font-family: var(--mono); margin-top: 2px; }
  .kpi .k-sub { font-size: 11px; color: var(--muted); }

  .tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    padding: 12px 20px 6px;
  }
  .tab {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 999px;
    padding: 6px 12px;
    font-size: 12.5px;
    font-weight: 600;
    cursor: pointer;
    color: var(--muted);
  }
  .tab.active {
    background: var(--accent);
    color: #06131f;
    border-color: var(--accent);
  }
  .tab.dissent-tab.active {
    background: var(--dissent);
    color: #ffffff;
    border-color: var(--dissent);
  }
  .tab.spot-tab.active {
    background: #10b981;
    color: #04241a;
    border-color: #10b981;
  }

  .filters {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    padding: 8px 20px 12px;
    border-bottom: 1px solid var(--border);
  }
  .filters input[type="search"] { min-width: 220px; flex: 1; }
  .filters label { font-size: 12px; color: var(--muted); display: flex; align-items: center; gap: 5px; }

  .stats-strip {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    padding: 8px 20px;
    font-size: 12.5px;
    color: var(--muted);
    background: var(--panel2);
    border-bottom: 1px solid var(--border);
  }
  .pill {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11.5px;
    font-weight: 700;
    font-family: var(--mono);
  }
  .pill-pos { background: var(--pos-bg); color: var(--pos); border: 1px solid var(--pos); }
  .pill-neg { background: var(--neg-bg); color: var(--neg); border: 1px solid var(--neg); }
  .pill-drop { background: var(--drop-bg); color: var(--drop); border: 1px solid var(--drop); }
  .pill-dissent { background: var(--dissent-bg); color: var(--dissent); border: 1px solid var(--dissent); }
  .pill-meta { background: var(--panel2); color: var(--muted); border: 1px solid var(--border); font-weight: 500; }
  .pill-blind { background: rgba(124, 58, 237, 0.18); color: #c4b5fd; border: 1px solid #7c3aed; }

  main {
    max-width: 1480px;
    margin: 0 auto;
    padding: 14px 20px 60px;
  }
  .card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    margin-bottom: 14px;
    overflow: hidden;
    transition: border-color 0.15s;
  }
  .card.focused { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }
  .card.verdict-0 { border-left: 4px solid var(--neg); }
  .card.verdict-1 { border-left: 4px solid var(--pos); }
  .card.verdict--1 { border-left: 4px solid var(--drop); }

  .card-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    padding: 10px 14px;
    background: var(--panel2);
    border-bottom: 1px solid var(--border);
  }
  .card-badges { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .card-id { font-family: var(--mono); font-weight: 700; font-size: 13px; }

  .compare {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    padding: 12px 14px;
  }
  @media (max-width: 900px) {
    .compare { grid-template-columns: 1fr; }
  }
  .side {
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 10px 12px;
  }
  .side-title {
    font-size: 11px;
    font-family: var(--mono);
    color: var(--muted);
    margin-bottom: 6px;
    display: flex;
    justify-content: space-between;
  }
  .side-text {
    white-space: pre-wrap;
    word-break: break-word;
    font-size: 13.5px;
    line-height: 1.55;
  }
  .w-del { background: var(--del-bg); color: var(--del-fg); padding: 1px 2px; border-radius: 3px; }
  .w-add { background: var(--add-bg); color: var(--add-fg); padding: 1px 2px; border-radius: 3px; }

  .meta-bar {
    padding: 8px 14px;
    font-size: 12px;
    color: var(--muted);
    border-top: 1px solid var(--border);
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .meta-bar code { font-family: var(--mono); color: var(--text); font-size: 11.5px; }
  .dissent-box {
    background: var(--dissent-bg);
    border: 1px solid var(--dissent);
    color: var(--text);
    padding: 7px 10px;
    border-radius: 6px;
    font-size: 12.5px;
    margin-top: 4px;
  }
  .blind-notice {
    padding: 8px 14px;
    font-size: 12px;
    color: #c4b5fd;
    background: rgba(124, 58, 237, 0.10);
    border-top: 1px solid var(--border);
  }

  .controls {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    padding: 10px 14px;
    border-top: 1px solid var(--border);
    background: var(--panel2);
  }
  .controls .btn-verdict {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 7px 12px;
  }
  .cur-tag {
    font-size: 10.5px;
    font-family: var(--mono);
    opacity: 0.85;
    padding: 1px 5px;
    border-radius: 4px;
    background: rgba(148, 163, 184, 0.18);
  }
  .controls button.selected-0 { background: var(--neg); color: #051630; border-color: var(--neg); }
  .controls button.selected-1 { background: var(--pos); color: #052e16; border-color: var(--pos); }
  .controls button.selected--1 { background: var(--drop); color: #1c1000; border-color: var(--drop); }
  .controls button.selected-0 .cur-tag,
  .controls button.selected-1 .cur-tag,
  .controls button.selected--1 .cur-tag {
    background: rgba(0, 0, 0, 0.22);
    color: inherit;
  }
  .verdict-status {
    font-size: 12px;
    font-family: var(--mono);
    font-weight: 700;
  }
  .note-input { flex: 1; min-width: 210px; }

  .pager {
    display: flex;
    justify-content: center;
    align-items: center;
    gap: 10px;
    margin-top: 18px;
  }
  table.ledger {
    width: 100%;
    border-collapse: collapse;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    overflow: hidden;
    font-size: 12.5px;
  }
  table.ledger th, table.ledger td {
    text-align: left;
    padding: 8px 10px;
    border-bottom: 1px solid var(--border);
    font-family: var(--mono);
  }
  table.ledger td.prose { font-family: var(--sans); }
  table.ledger th { background: var(--panel2); color: var(--muted); font-size: 11px; text-transform: uppercase; }
  .kbd {
    display: inline-block;
    padding: 1px 5px;
    font-family: var(--mono);
    font-size: 11px;
    border: 1px solid var(--border);
    border-radius: 4px;
    background: var(--panel);
    color: var(--text);
  }
</style>
</head>
<body>

<header>
  <div class="header-top">
    <div class="title-wrap">
      <h1>dataset_v4.1 — Human Spot-Check &amp; Binary Control Viewer</h1>
      <div class="subtitle" id="hdrSub"></div>
    </div>
    <div class="header-actions">
      <button id="btnBlind" title="Hide current dataset label & AI rationale until you pick your verdict (B)">Blind Mode: OFF</button>
      <button id="btnDiffToggle" title="Toggle inline word diff highlight">Diff Highlight: ON</button>
      <button id="btnTheme" title="Toggle dark/light theme">Theme</button>
      <button id="btnExport" class="btn-primary">Export Controls JSON</button>
      <button id="btnImport">Import JSON</button>
      <input type="file" id="fileImport" accept=".json" style="display:none" />
      <button id="btnClear" title="Clear localStorage review state">Reset Controls</button>
    </div>
  </div>
</header>

<section class="guide-banner" id="guideBanner">
  <div class="guide-head">
    <strong>How to judge each pair — imagine the Curator already has Rule A in memory and just drafted Rule B:</strong>
    <button id="btnToggleGuide" style="font-size:12px;padding:3px 8px">Hide Guide</button>
  </div>
  <div class="guide-grid" id="guideGrid">
    <div class="guide-item">
      <span class="g-tag g-sep">Keep Separate (0) · DISTINCT_COEXISTS</span>
      <div><strong>Two different rules.</strong> They may mention the same file or feature, but they govern different triggers, tools, roles, or promises. The Curator should <strong>keep both</strong> in memory side-by-side.</div>
    </div>
    <div class="guide-item">
      <span class="g-tag g-same">Same Rule · Update (1) · SAME_GUARANTEE_TARGET</span>
      <div><strong>Same core guarantee.</strong> Rule B rewrites, refines, replaces, or is fully contained inside Rule A (same subject &amp; trigger). The Curator should <strong>update Rule A</strong> instead of minting a duplicate.</div>
    </div>
    <div class="guide-item">
      <span class="g-tag g-drop">Too Fuzzy · Drop (-1) · AMBIGUOUS_DROP</span>
      <div><strong>Genuinely messy partial overlap.</strong> Two big bundles share one core clause while also owning large unrelated duties, so neither 0 nor 1 is clean. Drop from training/eval.</div>
    </div>
  </div>
</section>

<section class="kpi-row" id="kpiRow"></section>

<nav class="tabs" id="tabsBar"></nav>

<section class="filters" id="filtersBar">
  <input type="search" id="qSearch" placeholder="Search pair_id, INV-ID, statement text, reason, or file..." />
  <label>Split
    <select id="fSplit">
      <option value="all">All</option>
      <option value="train">train</option>
      <option value="val_hist">val_hist</option>
      <option value="val_live">val_live</option>
    </select>
  </label>
  <label>Current Label
    <select id="fLabel">
      <option value="all">All</option>
      <option value="0">0 · Keep Separate</option>
      <option value="1">1 · Same Rule (Update)</option>
      <option value="-1">-1 · Dropped</option>
    </select>
  </label>
  <label>Stratum
    <select id="fStratum"><option value="all">All</option></select>
  </label>
  <label>My Verdict
    <select id="fReview">
      <option value="all">All</option>
      <option value="unreviewed">Unreviewed</option>
      <option value="reviewed">Reviewed</option>
      <option value="matches">Matches Current</option>
      <option value="overrides">Overrides Current</option>
      <option value="v0">My Verdict = 0 (Separate)</option>
      <option value="v1">My Verdict = 1 (Same Rule)</option>
      <option value="vdrop">My Verdict = -1 (Drop)</option>
      <option value="noted">With Note</option>
    </select>
  </label>
  <label>Cos
    <input type="number" id="fCosMin" step="0.05" min="0" max="1" value="0.00" style="width:66px" />–
    <input type="number" id="fCosMax" step="0.05" min="0" max="1" value="1.00" style="width:66px" />
  </label>
  <label>Sort
    <select id="fSort">
      <option value="default">Queue / Default Order</option>
      <option value="cos_desc">Cosine ↓</option>
      <option value="cos_asc">Cosine ↑</option>
      <option value="ov_asc">Word Overlap ↑</option>
      <option value="sf_desc">Shared Files ↓</option>
      <option value="id_asc">Pair ID</option>
      <option value="shuffle">Random Shuffle</option>
    </select>
  </label>
  <button id="btnReshuffle" style="display:none">Shuffle Again</button>
</section>

<div class="stats-strip">
  <div id="matchSummary"></div>
  <div id="reviewSummary"></div>
  <div>Shortcuts: <span class="kbd">0</span> Separate · <span class="kbd">1</span> Same Rule · <span class="kbd">X</span> Drop · <span class="kbd">J</span>/<span class="kbd">K</span> Next/Prev · <span class="kbd">B</span> Blind</div>
</div>

<main id="main"></main>

<script>
const MANIFEST = __MANIFEST_JSON__;
const ACTIVE = __ACTIVE_JSON__;
const DROPPED = __DROPPED_JSON__;
const LEDGER = __LEDGER_JSON__;
const SPOT100 = __SPOT100_JSON__;

const SPOT_ORDER = Object.fromEntries(SPOT100.map(s => [s.pair_id, s.spot_check_order]));
const SPOT_BUCKET = Object.fromEntries(SPOT100.map(s => [s.pair_id, s.bucket]));
const DISSENT_IDS = new Set(ACTIVE.filter(r => r.architect_dissent).map(r => r.pair_id));
const ACTIVE_BY_ID = Object.fromEntries(ACTIVE.map(r => [r.pair_id, r]));

const STORAGE_KEY = "ar_dataset_v41_human_verdicts_v1";
let controls = {};
try { controls = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}"); } catch (e) { controls = {}; }

let currentTab = "dissent";
let diffOn = true;
let blindMode = false;
let page = 1;
const PAGE_SIZE = 25;
let focusIdx = 0;
let shuffleSeed = 20261202;

const DROPPED_NORM = DROPPED.map((d, idx) => ({
  pair_id: d.r2_pair_id || d.r1_pair_id || ("DROP-" + String(idx + 1).padStart(3, "0")),
  split: "dropped",
  stratum: d.adjudication_source || "dropped",
  label: -1,
  label_name: "AMBIGUOUS_DROP",
  audited: true,
  adjudication_source: d.adjudication_source || "dropped",
  adjudication_provenance: d.adjudication_provenance || "",
  relabel_changed: false,
  relabel_reason: d.reason || "",
  inv_a: (d.key || "").split("__")[0] || "",
  inv_b: (d.key || "").split("__")[1] || "",
  cosine: d.cosine ?? 0,
  shared_files_count: d.shared_files_count ?? 0,
  shared_files: [],
  word_overlap_ratio: 0,
  text_a: d.text_a || "",
  text_b: d.text_b || "",
  architect_dissent: false,
  votes: d.votes || null,
}));

function saveControls() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(controls));
  renderReviewSummary();
}

function escapeHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function labelHumanName(lbl) {
  if (lbl === 0) return "0 · Keep Separate";
  if (lbl === 1) return "1 · Same Rule (Update)";
  return "-1 · Too Fuzzy (Drop)";
}

function wordDiffHtml(a, b) {
  if (!diffOn) return [escapeHtml(a), escapeHtml(b)];
  const wa = String(a || "").split(/(\s+)/);
  const wb = String(b || "").split(/(\s+)/);
  const ta = wa.filter((_, i) => i % 2 === 0);
  const tb = wb.filter((_, i) => i % 2 === 0);
  const m = ta.length, n = tb.length;
  if (m * n > 90000) return [escapeHtml(a), escapeHtml(b)];
  const dp = Array.from({ length: m + 1 }, () => new Uint16Array(n + 1));
  for (let i = m - 1; i >= 0; i--) {
    const la = ta[i].toLowerCase();
    for (let j = n - 1; j >= 0; j--) {
      if (la === tb[j].toLowerCase()) dp[i][j] = dp[i + 1][j + 1] + 1;
      else dp[i][j] = dp[i + 1][j] >= dp[i][j + 1] ? dp[i + 1][j] : dp[i][j + 1];
    }
  }
  const keepA = new Uint8Array(m);
  const keepB = new Uint8Array(n);
  let i = 0, j = 0;
  while (i < m && j < n) {
    if (ta[i].toLowerCase() === tb[j].toLowerCase()) { keepA[i] = 1; keepB[j] = 1; i++; j++; }
    else if (dp[i + 1][j] >= dp[i][j + 1]) i++;
    else j++;
  }
  const buildSide = (tokens, keep, cls) => {
    let out = "", ti = 0;
    for (let k = 0; k < tokens.length; k++) {
      if (k % 2 === 1) { out += escapeHtml(tokens[k]); continue; }
      const esc = escapeHtml(tokens[k]);
      out += keep[ti] ? esc : `<span class="${cls}">${esc}</span>`;
      ti++;
    }
    return out;
  };
  return [buildSide(wa, keepA, "w-del"), buildSide(wb, keepB, "w-add")];
}

function seededRand(seed) {
  let s = seed >>> 0;
  return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
}

function initHeaderAndKPIs() {
  const cut = MANIFEST.cutoff;
  document.getElementById("hdrSub").textContent =
    `${MANIFEST.schema} · SHA ${MANIFEST.all_records_sha256.slice(0,12)} · cutoff ${cut.commit_sha} · val_live byte-identical to v4 · RH=0`;

  const bl = MANIFEST.baselines;
  const ov = MANIFEST.id_disjoint_pools;
  const tp = MANIFEST.train_positive_stratum_breakdown;
  const ra = MANIFEST.revision_audit_summary;
  const sumOv = ov.overlap_train_val_hist + ov.overlap_train_val_live + ov.overlap_val_hist_val_live + ov.overlap_leaf_train_val_hist + ov.overlap_exact_text_val_hist_val_live;

  const kpis = [
    ["Active Pairs", `${MANIFEST.total_records}`, `train ${bl.train.n} · val_hist ${bl.val_hist.n} · val_live ${bl.val_live.n}`],
    ["Train Real Diff-ID 1s", `${tp.real_diff_id} (${tp.real_diff_id_pct}%)`, `was 16 in v4 · +${MANIFEST.v41_mined_cross_id_summary.added_1} mined`],
    ["val_live (Primary)", `F1 ${bl.val_live.best_cosine_only_f1.toFixed(3)}`, `cos ${(bl.val_live.best_cosine_only_acc*100).toFixed(1)}% vs all-0 ${(bl.val_live.all_zero_acc*100).toFixed(1)}%`],
    ["Low-Cos Revs Audited", `${ra.audited_hist_transitions}/${ra.active_hist_transitions}`, `${ra.unaudited_low_cos_lt_075} unaudited <0.75 remaining`],
    ["Overlaps / Conflicts", `${sumOv} / ${ov.cluster_conflicts}`, `0 leaks into frozen AR/RH holdouts`],
    ["Human Spot-Check", `17 + 100`, `17 seat dissent + 100 stratified`],
  ];
  document.getElementById("kpiRow").innerHTML = kpis.map(([l, v, s]) =>
    `<div class="kpi"><div class="k-label">${l}</div><div class="k-val">${v}</div><div class="k-sub">${s}</div></div>`
  ).join("");

  const strata = [...new Set(ACTIVE.map(r => r.stratum))].sort();
  const sel = document.getElementById("fStratum");
  strata.forEach(st => {
    const o = document.createElement("option");
    o.value = st; o.textContent = st;
    sel.appendChild(o);
  });

  const dissentCnt = DISSENT_IDS.size;
  const v41NewCnt = ACTIVE.filter(r => r.v41_audit).length;
  const vlCnt = ACTIVE.filter(r => r.split === "val_live").length;

  const tabs = [
    ["dissent", `⚑ Seat Dissent (${dissentCnt})`, "dissent-tab"],
    ["spot100", `🎲 Human Spot-Check (${SPOT100.length})`, "spot-tab"],
    ["v41_new", `🆕 v4.1 Cross-ID & Risk-Audited (${v41NewCnt})`, ""],
    ["val_live", `★ val_live (${vlCnt})`, ""],
    ["all", `📋 All Active (${ACTIVE.length})`, ""],
    ["dropped", `✂ Dropped -1 (${DROPPED.length})`, ""],
    ["ledger", `🛡 Exclusions Ledger (${LEDGER.length})`, ""],
  ];
  const tb = document.getElementById("tabsBar");
  tb.innerHTML = tabs.map(([id, label, extraCls]) =>
    `<button class="tab ${extraCls} ${id === currentTab ? "active" : ""}" data-tab="${id}">${label}</button>`
  ).join("");
  tb.querySelectorAll(".tab").forEach(btn => {
    btn.onclick = () => {
      currentTab = btn.dataset.tab;
      page = 1;
      focusIdx = 0;
      tb.querySelectorAll(".tab").forEach(b => b.classList.toggle("active", b === btn));
      render();
    };
  });
}

function getFilteredItems() {
  let pool;
  if (currentTab === "dissent") pool = ACTIVE.filter(r => r.architect_dissent);
  else if (currentTab === "spot100") pool = ACTIVE.filter(r => SPOT_ORDER[r.pair_id] !== undefined);
  else if (currentTab === "v41_new") pool = ACTIVE.filter(r => Boolean(r.v41_audit));
  else if (currentTab === "val_live") pool = ACTIVE.filter(r => r.split === "val_live");
  else if (currentTab === "dropped") pool = DROPPED_NORM;
  else pool = ACTIVE;

  const q = document.getElementById("qSearch").value.trim().toLowerCase();
  const sp = document.getElementById("fSplit").value;
  const lb = document.getElementById("fLabel").value;
  const st = document.getElementById("fStratum").value;
  const rv = document.getElementById("fReview").value;
  const cmin = parseFloat(document.getElementById("fCosMin").value) || 0;
  const cmax = parseFloat(document.getElementById("fCosMax").value) || 1;
  const sort = document.getElementById("fSort").value;
  document.getElementById("btnReshuffle").style.display = sort === "shuffle" ? "inline-block" : "none";

  let out = pool.filter(r => {
    if (sp !== "all" && r.split !== sp) return false;
    if (lb !== "all" && String(r.label) !== lb) return false;
    if (st !== "all" && r.stratum !== st) return false;
    const c = Number(r.cosine ?? 0);
    if (c < cmin || c > cmax) return false;
    const ctrl = controls[r.pair_id];
    const hasVerdict = ctrl && ctrl.chosen_label !== undefined;
    if (rv === "unreviewed" && hasVerdict) return false;
    if (rv === "reviewed" && !hasVerdict) return false;
    if (rv === "matches" && (!hasVerdict || ctrl.chosen_label !== r.label)) return false;
    if (rv === "overrides" && (!hasVerdict || ctrl.chosen_label === r.label)) return false;
    if (rv === "v0" && (!hasVerdict || ctrl.chosen_label !== 0)) return false;
    if (rv === "v1" && (!hasVerdict || ctrl.chosen_label !== 1)) return false;
    if (rv === "vdrop" && (!hasVerdict || ctrl.chosen_label !== -1)) return false;
    if (rv === "noted" && (!ctrl || !ctrl.note)) return false;
    if (q) {
      const hay = [r.pair_id, r.inv_a, r.inv_b, r.text_a, r.text_b, r.relabel_reason, r.stratum, (r.shared_files||[]).join(" "), r.dissent_note || ""].join(" ").toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  if (sort === "default") {
    if (currentTab === "spot100") out.sort((a, b) => (SPOT_ORDER[a.pair_id] || 999) - (SPOT_ORDER[b.pair_id] || 999));
    else if (currentTab === "v41_new") out.sort((a, b) => (a.stratum === "mined_cross_id_supersedes_or_merge" ? 0 : 1) - (b.stratum === "mined_cross_id_supersedes_or_merge" ? 0 : 1) || (a.cosine - b.cosine));
    else out.sort((a, b) => (b.cosine ?? 0) - (a.cosine ?? 0));
  }
  else if (sort === "cos_desc") out.sort((a, b) => (b.cosine ?? 0) - (a.cosine ?? 0));
  else if (sort === "cos_asc") out.sort((a, b) => (a.cosine ?? 0) - (b.cosine ?? 0));
  else if (sort === "ov_asc") out.sort((a, b) => (a.word_overlap_ratio ?? 0) - (b.word_overlap_ratio ?? 0));
  else if (sort === "sf_desc") out.sort((a, b) => (b.shared_files_count ?? 0) - (a.shared_files_count ?? 0));
  else if (sort === "id_asc") out.sort((a, b) => String(a.pair_id).localeCompare(String(b.pair_id)));
  else if (sort === "shuffle") {
    const rand = seededRand(shuffleSeed);
    out = out.slice();
    for (let i = out.length - 1; i > 0; i--) {
      const j = Math.floor(rand() * (i + 1));
      [out[i], out[j]] = [out[j], out[i]];
    }
  }
  return out;
}

function computeQueueStats() {
  let dDone = 0, dMaj0 = 0, dDs1 = 0, dDrop = 0;
  for (const pid of DISSENT_IDS) {
    const c = controls[pid];
    if (c && c.chosen_label !== undefined) {
      dDone++;
      if (c.chosen_label === 0) dMaj0++;
      else if (c.chosen_label === 1) dDs1++;
      else dDrop++;
    }
  }
  let sDone = 0, sAgree = 0, sOverride = 0;
  for (const s of SPOT100) {
    const c = controls[s.pair_id];
    if (c && c.chosen_label !== undefined) {
      sDone++;
      const orig = ACTIVE_BY_ID[s.pair_id]?.label;
      if (c.chosen_label === orig) sAgree++;
      else sOverride++;
    }
  }
  return { dDone, dMaj0, dDs1, dDrop, sDone, sAgree, sOverride };
}

function renderReviewSummary() {
  const st = computeQueueStats();
  const totalJudged = Object.values(controls).filter(v => v.chosen_label !== undefined).length;
  const sPct = st.sDone ? `${((100 * st.sAgree) / st.sDone).toFixed(1)}% agree` : "—";
  document.getElementById("reviewSummary").innerHTML =
    `<strong>Dissent 17:</strong> ${st.dDone}/17 (<span style="color:var(--neg)">0:${st.dMaj0}</span> · <span style="color:var(--pos)">1:${st.dDs1}</span> · <span style="color:var(--drop)">-1:${st.dDrop}</span>) &nbsp;|&nbsp; ` +
    `<strong>Spot-100:</strong> ${st.sDone}/100 (${sPct}) &nbsp;|&nbsp; <strong>Total judged:</strong> ${totalJudged}`;
}

function setVerdict(pid, chosenLabel, origLabel) {
  controls[pid] = controls[pid] || {};
  if (controls[pid].chosen_label === chosenLabel) {
    delete controls[pid].chosen_label;
    delete controls[pid].agreed_with_dataset;
  } else {
    controls[pid].chosen_label = chosenLabel;
    controls[pid].orig_label = origLabel;
    controls[pid].agreed_with_dataset = (chosenLabel === origLabel);
    controls[pid].judged_in_blind_mode = blindMode;
  }
  saveControls();
  render();
}

function setNote(pid, val, origLabel) {
  controls[pid] = controls[pid] || { orig_label: origLabel };
  controls[pid].note = val;
  saveControls();
}

function renderLedger() {
  const q = document.getElementById("qSearch").value.trim().toLowerCase();
  const rows = LEDGER.filter(r => !q || JSON.stringify(r).toLowerCase().includes(q));
  document.getElementById("matchSummary").textContent = `Showing ${rows.length} of ${LEDGER.length} exclusion ledger rows`;
  document.getElementById("main").innerHTML = `
    <table class="ledger">
      <thead><tr><th>#</th><th>Key</th><th>Kind</th><th>History File</th><th>Reason</th></tr></thead>
      <tbody>
        ${rows.map((r, i) => `
          <tr>
            <td>${i + 1}</td>
            <td>${escapeHtml(r.key || "")}</td>
            <td>${escapeHtml(r.kind || "")}</td>
            <td>${escapeHtml(r.history_file || "-")}</td>
            <td class="prose">${escapeHtml(r.reason || "")}</td>
          </tr>
        `).join("")}
      </tbody>
    </table>`;
}

function render() {
  renderReviewSummary();
  const filtersBar = document.getElementById("filtersBar");
  if (currentTab === "ledger") {
    filtersBar.querySelectorAll("label, #btnReshuffle").forEach(el => el.style.display = "none");
    renderLedger();
    return;
  }
  filtersBar.querySelectorAll("label").forEach(el => el.style.display = "flex");

  const items = getFilteredItems();
  const totalPages = Math.max(1, Math.ceil(items.length / PAGE_SIZE));
  if (page > totalPages) page = totalPages;
  const start = (page - 1) * PAGE_SIZE;
  const slice = items.slice(start, start + PAGE_SIZE);
  if (focusIdx >= slice.length) focusIdx = Math.max(0, slice.length - 1);

  document.getElementById("matchSummary").textContent =
    `Showing ${slice.length ? start + 1 : 0}–${start + slice.length} of ${items.length} matching pairs (Page ${page}/${totalPages})`;

  const main = document.getElementById("main");
  if (!slice.length) {
    main.innerHTML = `<div class="card" style="padding:24px;text-align:center;color:var(--muted)">No pairs match your current filters.</div>`;
    return;
  }

  main.innerHTML = slice.map((r, idx) => {
    const [ha, hb] = wordDiffHtml(r.text_a, r.text_b);
    const ctrl = controls[r.pair_id] || {};
    const hasVerdict = ctrl.chosen_label !== undefined;
    const hideMeta = blindMode && !hasVerdict;
    const stateCls = hasVerdict ? `verdict-${ctrl.chosen_label}` : "";
    const lblPill = hideMeta
      ? `<span class="pill pill-blind">🔒 Blind (pick your verdict to reveal)</span>`
      : r.label === 1
      ? `<span class="pill pill-pos">Current: 1 · Same Rule (Update)</span>`
      : r.label === 0
      ? `<span class="pill pill-neg">Current: 0 · Keep Separate</span>`
      : `<span class="pill pill-drop">Current: -1 · Dropped</span>`;
    const curTag = (val) => (!hideMeta && r.label === val) ? `<span class="cur-tag">current</span>` : "";
    const verdictBadge = !hasVerdict
      ? ""
      : ctrl.chosen_label === r.label
      ? `<span class="verdict-status" style="color:var(--pos)">✓ Matches dataset (${labelHumanName(ctrl.chosen_label)})</span>`
      : `<span class="verdict-status" style="color:var(--dissent)">⇄ Overrides dataset → ${labelHumanName(ctrl.chosen_label)}</span>`;
    const filesStr = (r.shared_files && r.shared_files.length) ? r.shared_files.join(", ") : "(none)";
    const spotBadge = SPOT_ORDER[r.pair_id] !== undefined
      ? `<span class="pill pill-meta">🎲 Spot #${SPOT_ORDER[r.pair_id]} (${escapeHtml(SPOT_BUCKET[r.pair_id])})</span>`
      : "";
    return `
      <article class="card ${stateCls} ${idx === focusIdx ? "focused" : ""}" data-idx="${idx}" data-pid="${escapeHtml(r.pair_id)}" data-orig="${r.label}">
        <div class="card-head">
          <div class="card-badges">
            <span class="card-id">${escapeHtml(r.pair_id)}</span>
            ${lblPill}
            ${spotBadge}
            <span class="pill pill-meta">${escapeHtml(r.split)}</span>
            <span class="pill pill-meta">${escapeHtml(r.stratum)}</span>
            ${(!hideMeta && r.architect_dissent) ? `<span class="pill pill-dissent">⚑ Dissent: DeepSeek wanted 1 · Majority chose 0</span>` : ""}
            ${r.v41_audit ? `<span class="pill pill-pos">🆕 v4.1 audited</span>` : ""}
          </div>
          <div class="card-badges">
            <span class="pill pill-meta">cos ${Number(r.cosine ?? 0).toFixed(4)}</span>
            <span class="pill pill-meta">sf ${r.shared_files_count ?? 0}</span>
            <span class="pill pill-meta">ov ${Number(r.word_overlap_ratio ?? 0).toFixed(2)}</span>
          </div>
        </div>
        <div class="compare">
          <div class="side">
            <div class="side-title"><span>Rule A (Existing): <strong>${escapeHtml(r.inv_a || "synthetic")}</strong></span><span>${(r.text_a||"").length} chars</span></div>
            <div class="side-text">${ha}</div>
          </div>
          <div class="side">
            <div class="side-title"><span>Rule B (Draft / Candidate): <strong>${escapeHtml(r.inv_b || "synthetic")}</strong></span><span>${(r.text_b||"").length} chars</span></div>
            <div class="side-text">${hb}</div>
          </div>
        </div>
        ${hideMeta ? `
          <div class="blind-notice">🔒 <strong>Blind Mode ON</strong> — Current dataset label, AI rationale, and seat-dissent notes are hidden until you pick <strong>Keep Separate (0)</strong>, <strong>Same Rule · Update (1)</strong>, or <strong>Too Fuzzy · Drop (-1)</strong>. Shared files: <code>${escapeHtml(filesStr)}</code></div>
        ` : `
          <div class="meta-bar">
            <div><strong>Source:</strong> <code>${escapeHtml(r.adjudication_source || "-")}</code>${r.adjudication_provenance ? ` (<code>${escapeHtml(r.adjudication_provenance)}</code>)` : ""} · <strong>Shared files:</strong> <code>${escapeHtml(filesStr)}</code>${r.history_file ? ` · <strong>History:</strong> <code>${escapeHtml(r.history_file)} (${escapeHtml(r.effect || "-")} ${r.from_rev != null ? `r${r.from_rev}→${r.to_rev}` : ""})</code>` : ""}</div>
            <div><strong>Rationale:</strong> ${escapeHtml(r.relabel_reason || "-")}</div>
            ${r.curator_reason ? `<div><strong>Original Curator / Mining Note:</strong> ${escapeHtml(r.curator_reason)}</div>` : ""}
            ${r.architect_dissent ? `<div class="dissent-box"><strong>⚑ Why the seats disagreed:</strong> Majority (Opus + Riemann + dual-order Gemini) labeled this <strong>0 · Keep Separate</strong>. DeepSeek dissented and argued <strong>1 · Same Rule (Update)</strong>. ${escapeHtml(r.dissent_note || "")}</div>` : ""}
          </div>
        `}
        <div class="controls">
          <button class="btn-verdict ${ctrl.chosen_label === 0 ? "selected-0" : ""}" onclick="setVerdict('${escapeHtml(r.pair_id)}',0,${r.label})">Keep Separate (0) ${curTag(0)}</button>
          <button class="btn-verdict ${ctrl.chosen_label === 1 ? "selected-1" : ""}" onclick="setVerdict('${escapeHtml(r.pair_id)}',1,${r.label})">Same Rule · Update (1) ${curTag(1)}</button>
          <button class="btn-verdict ${ctrl.chosen_label === -1 ? "selected--1" : ""}" onclick="setVerdict('${escapeHtml(r.pair_id)}',-1,${r.label})">Too Fuzzy · Drop (-1) ${curTag(-1)}</button>
          ${verdictBadge}
          <input class="note-input" type="text" placeholder="Optional note for this pair..." value="${escapeHtml(ctrl.note || "")}" onchange="setNote('${escapeHtml(r.pair_id)}', this.value, ${r.label})" />
        </div>
      </article>`;
  }).join("") + `
    <div class="pager">
      <button ${page <= 1 ? "disabled" : ""} onclick="page--; focusIdx=0; render(); window.scrollTo(0,0)">← Prev</button>
      <span>Page ${page} of ${totalPages}</span>
      <button ${page >= totalPages ? "disabled" : ""} onclick="page++; focusIdx=0; render(); window.scrollTo(0,0)">Next →</button>
    </div>`;

  main.querySelectorAll(".card").forEach(c => {
    c.addEventListener("click", (e) => {
      if (e.target.tagName === "INPUT" || e.target.tagName === "BUTTON") return;
      focusIdx = Number(c.dataset.idx);
      main.querySelectorAll(".card").forEach(x => x.classList.toggle("focused", Number(x.dataset.idx) === focusIdx));
    });
  });
}

// Wire controls
["qSearch", "fSplit", "fLabel", "fStratum", "fReview", "fCosMin", "fCosMax", "fSort"].forEach(id => {
  document.getElementById(id).addEventListener("input", () => { page = 1; focusIdx = 0; render(); });
  document.getElementById(id).addEventListener("change", () => { page = 1; focusIdx = 0; render(); });
});
document.getElementById("btnReshuffle").onclick = () => { shuffleSeed = Math.floor(Math.random() * 1e9); page = 1; focusIdx = 0; render(); };
document.getElementById("btnDiffToggle").onclick = (e) => {
  diffOn = !diffOn;
  e.target.textContent = `Diff Highlight: ${diffOn ? "ON" : "OFF"}`;
  render();
};
function toggleBlind() {
  blindMode = !blindMode;
  const btn = document.getElementById("btnBlind");
  btn.textContent = `Blind Mode: ${blindMode ? "ON" : "OFF"}`;
  btn.classList.toggle("btn-blind-on", blindMode);
  render();
}
document.getElementById("btnBlind").onclick = toggleBlind;
document.getElementById("btnToggleGuide").onclick = (e) => {
  const g = document.getElementById("guideGrid");
  const hidden = g.style.display === "none";
  g.style.display = hidden ? "grid" : "none";
  e.target.textContent = hidden ? "Hide Guide" : "Show Guide";
};
document.getElementById("btnTheme").onclick = () => document.body.classList.toggle("light");
document.getElementById("btnExport").onclick = () => {
  const st = computeQueueStats();
  const entries = Object.entries(controls).map(([pair_id, v]) => ({
    pair_id,
    ...v,
    in_dissent_17: DISSENT_IDS.has(pair_id),
    in_spot_check_100: SPOT_ORDER[pair_id] !== undefined,
    spot_check_bucket: SPOT_BUCKET[pair_id] || null,
  }));
  const judged = entries.filter(e => e.chosen_label !== undefined);
  const payload = {
    dataset_schema: MANIFEST.schema,
    all_records_sha256: MANIFEST.all_records_sha256,
    exported_at: new Date().toISOString(),
    summary: {
      total_judged: judged.length,
      matched_dataset: judged.filter(e => e.agreed_with_dataset).length,
      overrode_dataset: judged.filter(e => !e.agreed_with_dataset).length,
      dissent_17: {
        judged: st.dDone,
        total: DISSENT_IDS.size,
        agreed_with_majority_0: st.dMaj0,
        agreed_with_deepseek_1: st.dDs1,
        dropped_minus1: st.dDrop,
      },
      spot_check_100: {
        judged: st.sDone,
        total: SPOT100.length,
        agreed_with_dataset: st.sAgree,
        overrode_dataset: st.sOverride,
        agreement_rate: st.sDone ? Number((st.sAgree / st.sDone).toFixed(4)) : null,
      },
    },
    verdicts: entries,
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "developer_controls_v41.json";
  a.click();
};
document.getElementById("btnImport").onclick = () => document.getElementById("fileImport").click();
document.getElementById("fileImport").onchange = (e) => {
  const f = e.target.files[0];
  if (!f) return;
  const rd = new FileReader();
  rd.onload = () => {
    try {
      const obj = JSON.parse(rd.result);
      for (const row of (obj.verdicts || obj.overrides || [])) {
        const { pair_id, ...rest } = row;
        controls[pair_id] = rest;
      }
      saveControls();
      render();
    } catch (err) { alert("Invalid JSON: " + err); }
  };
  rd.readAsText(f);
};
document.getElementById("btnClear").onclick = () => {
  if (!confirm("Reset all saved human verdicts in this browser?")) return;
  controls = {};
  saveControls();
  render();
};

// Keyboard shortcuts
document.addEventListener("keydown", (e) => {
  if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT" || e.target.tagName === "TEXTAREA") return;
  if (e.key === "b" || e.key === "B") { toggleBlind(); return; }
  const cards = document.querySelectorAll("#main .card");
  if (!cards.length) return;
  const cur = cards[focusIdx];
  if (e.key === "j" || e.key === "J") {
    focusIdx = Math.min(cards.length - 1, focusIdx + 1);
    cards.forEach((x, i) => x.classList.toggle("focused", i === focusIdx));
    cards[focusIdx].scrollIntoView({ behavior: "smooth", block: "center" });
  } else if (e.key === "k" || e.key === "K") {
    focusIdx = Math.max(0, focusIdx - 1);
    cards.forEach((x, i) => x.classList.toggle("focused", i === focusIdx));
    cards[focusIdx].scrollIntoView({ behavior: "smooth", block: "center" });
  } else if (cur && e.key === "0") {
    setVerdict(cur.dataset.pid, 0, Number(cur.dataset.orig));
  } else if (cur && e.key === "1") {
    setVerdict(cur.dataset.pid, 1, Number(cur.dataset.orig));
  } else if (cur && (e.key === "x" || e.key === "X")) {
    setVerdict(cur.dataset.pid, -1, Number(cur.dataset.orig));
  }
});

initHeaderAndKPIs();
render();
</script>
</body>
</html>
"""


def main() -> None:
    manifest = json.loads((OUT_DIR / "MANIFEST.json").read_text(encoding="utf-8"))
    active = json.loads((OUT_DIR / "all_records.json").read_text(encoding="utf-8"))
    dropped = json.loads((OUT_DIR / "dropped_records.json").read_text(encoding="utf-8"))
    ledger = json.loads((OUT_DIR / "split_exclusions_ledger.json").read_text(encoding="utf-8"))
    spot100 = json.loads((OUT_DIR / "stratified_spot_check_100.json").read_text(encoding="utf-8"))

    def safe_json(obj) -> str:
        return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")

    html = (
        HTML_TEMPLATE.replace("__MANIFEST_JSON__", safe_json(manifest))
        .replace("__ACTIVE_JSON__", safe_json(active))
        .replace("__DROPPED_JSON__", safe_json(dropped))
        .replace("__LEDGER_JSON__", safe_json(ledger))
        .replace("__SPOT100_JSON__", safe_json(spot100))
    )
    assert html.count("</script>") == 1, f"Expected exactly 1 </script> tag, found {html.count('</script>')}"
    assert "__MANIFEST_JSON__" not in html and "__SPOT100_JSON__" not in html
    out_path = OUT_DIR / "review_controls.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"Generated plain-English interactive HTML viewer -> {out_path} ({len(html):,} bytes)")


if __name__ == "__main__":
    main()
