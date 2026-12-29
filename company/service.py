"""Loopback control service. Not a trusted remote API."""
from __future__ import annotations
import argparse
import asyncio
import contextlib
import contextvars
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlsplit
import httpx
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from company import __version__, meetings
from company.core import Company, canonical, digest
from company.consultant import ConsultantDesk
from company.fstech_auth import (
    FSTECH_COOKIE_NAME,
    FsTechAccessDeniedError,
    FsTechAuthClient,
    FsTechAuthUnavailableError,
    FsTechCredentialsError,
)
from company.rate_limit import (
    EXEMPT_PATHS,
    UNAUTH_LIMITED_PATHS,
    RateLimitPolicy,
    RateLimiter,
    coerce_policy,
)

DEFAULT_DATA_DIR = ".local"
DEFAULT_DB = ".local/company.db"
DEFAULT_TOKEN_FILE = ".local/owner.token"
ASSETS_DIR = Path(__file__).resolve().parents[1] / "assets"

DESK_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>FS-Corporation — CEO desk</title>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"/>
<meta name="theme-color" content="#0d0e11"/>
<meta name="apple-mobile-web-app-capable" content="yes"/>
<meta name="mobile-web-app-capable" content="yes"/>
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent"/>
<meta name="apple-mobile-web-app-title" content="FS-Corporation"/>
<meta name="application-name" content="FS-Corporation"/>
<link rel="manifest" href="/desk-manifest.webmanifest"/>
<link rel="icon" type="image/png" sizes="32x32" href="/static/icons/favicon-32.png"/>
<link rel="icon" type="image/png" sizes="192x192" href="/static/icons/icon-192.png"/>
<link rel="icon" href="/favicon.ico" sizes="any"/>
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png"/>
<link rel="stylesheet" href="/static/cosmic-glass-tokens.css"/>
<link rel="stylesheet" href="/static/brand-fonts.css"/>
<link rel="stylesheet" href="/static/hq/world.css"/>
<style>
* { box-sizing: border-box; }
body { font-family: var(--font-body); background: radial-gradient(1200px 600px at 10% -10%, #12203a 0%, var(--midnight) 55%); color: var(--soft); margin: 0; }
.shell { display: flex; flex-direction: column; min-height: 100dvh; }
.rail { background: var(--midnight-elev); border-top: 1px solid var(--glass-border); padding: 1.4rem 1.5rem calc(1.5rem + env(safe-area-inset-bottom, 0px)); display: flex; flex-direction: column; gap: 1rem; margin-top: auto; }
.brand { font-family: var(--font-display); font-weight: 700; letter-spacing: 0.04em; margin: 0; color: var(--soft); }
.rail nav { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 0.9rem 1.25rem; }
.desk-version { margin: 0; padding-top: var(--space-3, 0.75rem); font-size: 0.75rem; }
.rail a { color: var(--soft); text-decoration: none; padding: 0.35rem 0.55rem; border-radius: 0.55rem; font-size: 0.86rem; }
.rail a:hover, .rail a:focus-visible { background: rgba(59,130,246,0.16); box-shadow: inset 0 0 0 1px var(--cosmic); }
.rail-group { display: flex; flex-direction: column; gap: 0.15rem; margin: 0; min-width: 0; }
.rail-group-label {
  font-size: 0.72rem;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--muted);
  padding: 0.15rem 0.55rem 0.25rem;
}
.rail-group a { padding-left: 0.55rem; font-size: 0.85rem; }
@media (max-width: 840px) {
  .rail nav { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
.workspace { flex: 1 0 auto; padding: 1.25rem 1.5rem 2rem; width: 100%; min-width: 0; overflow-x: hidden; }
.lede { color: var(--muted); margin: 0 0 1rem; }
.metrics { display: grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap: 0.75rem; margin-bottom: 0.75rem; }
.metric .value { font-size: 1.8rem; font-weight: 700; letter-spacing: 0.04em; }
.desk-grid { display: grid; grid-template-columns: minmax(0, 1.65fr) minmax(0, 1fr); gap: 0.75rem; align-items: start; }
.desk-grid > * { min-width: 0; }
pre { overflow-x: auto; white-space: pre-wrap; word-break: break-word; }
.glass { background: var(--glass); backdrop-filter: blur(16px); border: 1px solid var(--glass-border); border-radius: var(--radius-glass, 1rem); padding: 1rem; margin: 0 0 0.75rem; box-shadow: 0 0 0 1px rgba(255,255,255,0.03), 0 12px 40px rgba(0,0,0,0.28); }
h1, h2, h3 { margin: 0 0 0.5rem; }
h1 { font-family: var(--font-display); font-size: 1.7rem; }
h2 { font-size: 1.05rem; }
.muted { color: var(--muted); }
.row { display: flex; gap: 0.4rem; flex-wrap: wrap; margin: 0 0 0.6rem; }
.chip { border: 1px solid var(--glass-border); background: rgba(8,12,22,0.5); color: var(--soft); border-radius: 999px; padding: 0.2rem 0.65rem; font-size: 0.8rem; }
.chip.active { border-color: var(--cosmic); background: rgba(59,130,246,0.18); }
.tag { display: inline-block; border-radius: 999px; padding: 0.1rem 0.5rem; font-size: 0.75rem; }
.tag-success { color: var(--aurora); border: 1px solid rgba(52,211,153,0.4); }
.tag-proposal { color: #d8c4ff; border: 1px solid rgba(139,92,246,0.45); }
.tag-warning { color: var(--warning); border: 1px solid rgba(245,185,66,0.4); }
button.room { background: none; border: 0; color: var(--cosmic); cursor: pointer; padding: 0; font: inherit; text-align: left; }
input:not([type="checkbox"]):not([type="radio"]), textarea, select { width: 100%; color: var(--soft); background: rgba(8,12,22,0.6); border: 1px solid var(--glass-border); border-radius: 0.5rem; padding: 0.45rem; margin: 0.2rem 0 0.6rem; }
form.compact { border-top: 1px solid var(--glass-border); margin-top: 0.6rem; padding-top: 0.6rem; }
#iso, #floor { width: 100%; height: 100%; }
#iso [data-room-id], #floor [data-room-id], #floor [data-worker-id] { cursor: pointer; }
.iso-rise { transform-box: fill-box; transform-origin: center bottom; animation: iso-rise 0.7s ease-out; }
.activity-badge { fill: var(--warning); stroke: var(--soft); stroke-width: 0.7; pointer-events: none; }
.activity-pulse { animation: activity-pulse 1.8s ease-in-out infinite; transform-box: fill-box; transform-origin: center; }
@keyframes iso-rise { from { transform: translateY(8px); opacity: 0.4; } to { transform: none; opacity: 1; } }
@keyframes activity-pulse { 50% { transform: scale(1.35); opacity: 0.7; } }
@media (max-width: 840px) {
  .metrics, .desk-grid { grid-template-columns: 1fr; }
}
@media (prefers-reduced-motion: reduce) {
  * { animation: none !important; transition: none !important; }
}
</style>
<link rel="stylesheet" href="/static/hq/desk-ui.css"/>
<link rel="stylesheet" href="/static/hq/app-shell.css"/>
</head>
<body data-theme="cosmic-glass">
<div class="shell">
<main class="workspace">
<header class="desk-top-header">
<p class="desk-top-brand">FS-Corporation</p>
<h1 id="desk">CEO desk</h1>
<p class="lede">A clear view of persisted company state. Occupancy is not running-model count.</p>
</header>
<div class="ceo-command-bar" id="ceo-command-bar" role="region" aria-label="CEO command bar">
<div class="ceo-cmd-group">
<span class="ceo-status-pill"><span class="ceo-status-dot" id="ceo-ops-dot"></span><span id="ceo-ops-label">Operations Active</span></span>
<button type="button" class="chip chip-warn" id="ceo-pause-toggle-btn" disabled>Pause operations</button>
<span class="ceo-status-pill" id="ceo-keys-pill">API Keys: checking…</span>
<span class="ceo-status-pill" id="ceo-token-pill">Tokens: 0</span>
<button type="button" class="ceo-status-pill ceo-metric-pill" id="hq-harmony-pill" title="Open Office Metrics">Harmony —</button>
<button type="button" class="ceo-status-pill ceo-metric-pill" id="hq-efficiency-pill" title="Open Office Metrics">Efficiency —</button>
<button type="button" class="chip chip-success" id="cmd-new-project-wizard-btn" data-open-project-wizard="1" disabled>+ New Project Wizard</button>
<button type="button" class="ceo-status-pill ceo-ota-pill" id="ceo-ota-pill" hidden title="Software update available">⬆ Update</button>
<span class="ceo-status-pill" id="ceo-auth-pill" hidden>FS-Tech.io</span>
<button type="button" class="chip" id="ceo-signout-btn" hidden>Sign out</button>
<span class="muted" id="ceo-command-status" style="font-size:0.78rem"></span>
</div>
<div class="ceo-domain-tabs" role="tablist" aria-label="Workspace domain filter">
<button type="button" class="chip active" data-domain-tab="hq" role="tab" aria-selected="true">HQ 3D Campus</button>
<button type="button" class="chip" data-domain-tab="people" role="tab" aria-selected="false">Recruiting &amp; People</button>
<button type="button" class="chip" data-domain-tab="work" role="tab" aria-selected="false">Work &amp; Operations</button>
<button type="button" class="chip" data-domain-tab="money" role="tab" aria-selected="false">Finance &amp; Budgets</button>
<button type="button" class="chip" data-domain-tab="apis" role="tab" aria-selected="false">Agent APIs &amp; Limits</button>
<button type="button" class="chip" data-domain-tab="system" role="tab" aria-selected="false">Governance &amp; System</button>
<button type="button" class="chip" data-domain-tab="all" role="tab" aria-selected="false">All</button>
</div>
</div>
<div class="desk-subtabs-bar" id="desk-subtabs-bar" role="tablist" aria-label="Section sub-tabs" hidden></div>
<div class="metrics">
<section class="glass metric" id="metric-projects-card"><h2>Projects</h2><div class="value" id="metric-projects">00</div></section>
<section class="glass metric" id="metric-decisions-card"><h2>Pending decisions</h2><div class="value" id="metric-decisions">00</div></section>
<section class="glass metric" id="metric-departments-card"><h2>Departments</h2><div class="value" id="metric-departments">00</div></section>
</div>
<section class="glass auto-studio" id="auto-launch-studio" data-domain="home work">
<div class="section-header-row">
<div>
<h2>Auto-Generate Workforce &amp; Full Workflow</h2>
<p class="muted" id="auto-studio-subtitle" style="margin:0">Automatically staff all 14 HQ departments and run an end-to-end governed workflow whenever any API connection is active in API Manager.</p>
</div>
<span class="desk-badge neutral" id="auto-studio-conn-badge">Checking API Manager…</span>
</div>
<div class="auto-workflow-row">
<input id="auto-workflow-goal" placeholder="Optional project goal (leave blank to auto-generate with zero typing)…"/>
<select id="auto-workflow-domain" aria-label="Workflow domain">
<option value="software">Software</option>
<option value="hardware">Hardware (ESP32)</option>
</select>
<button type="button" class="chip chip-success" id="auto-gen-workforce-btn" data-req-scope="organization.write" disabled>Auto-Generate Workforce</button>
<button type="button" class="chip active" id="auto-gen-workflow-btn" data-req-scope="project.enroll" disabled>Generate Full Workflow</button>
</div>
<div id="auto-studio-status" class="muted" style="font-size:0.82rem;margin-top:0.3rem"></div>
<div id="auto-studio-result" class="desk-drawer" hidden></div>
</section>
<section class="glass" id="decisions" data-domain="home">
<div class="section-header-row"><h2>Decisions inbox</h2></div>
<ul id="proposal-list"></ul>
<h3>Owner escalations &amp; feedback</h3>
<ul id="owner-inbox-list"></ul>
<details class="desk-accordion">
<summary>Log owner escalation / feedback request</summary>
<div class="desk-accordion-body">
<form id="owner-escalation-form" class="compact">
<div class="cfg-grid-2">
<div><label for="esc-dept">Department ID</label><select id="esc-dept" required></select></div>
<div><label for="esc-kind">Kind</label><select id="esc-kind"><option value="escalation">Escalation</option><option value="approval_needed">Approval needed</option><option value="feedback">Feedback</option></select></div>
<div><label for="esc-subject">Subject</label><input id="esc-subject" placeholder="Need owner decision on scope" required/></div>
<div><label for="esc-project">Project ID (optional)</label><select id="esc-project"></select></div>
</div>
<label for="esc-body">Details</label><textarea id="esc-body" placeholder="Context and options for owner review" required></textarea>
<div class="row"><button type="submit" class="chip active" data-req-scope="owner.escalate" disabled>Submit escalation</button><span id="owner-escalation-status" class="muted"></span></div>
</form>
</div>
</details>
</section>
<section class="glass" id="consultant" data-domain="home"><h2>Consultant inbox</h2>
<div class="row">
<button type="button" class="chip" id="consultant-run-review-btn">Run heuristic review</button>
<span id="consultant-review-status" class="muted"></span>
</div>
<ul id="consultant-list"></ul><h3>Work-order measures</h3><ul id="consultant-measures-list"></ul></section>
<div class="desk-grid" id="hq-grid-wrap" data-domain="home">
<section class="glass" id="hq">
<div class="hq-toolbar hq-live-header">
<div>
<h2>Headquarters</h2>
<p class="muted" style="margin:0">Interactive 3D 4×4 hallway campus from persisted floorplans &amp; events. Occupancy is not running-model count.</p>
</div>
<div class="hq-toolbar-group">
<button type="button" class="chip" id="hq-fullscreen-btn">Full Screen</button>
<button type="button" class="chip active" id="hq-edit-sidebar-toggle" aria-controls="hq-edit-sidebar" aria-expanded="false">Edit Campus</button>
</div>
</div>
<span id="default-floorplan-status" class="muted"></span>
<div id="unmet-requirements" class="row" aria-label="Unmet room requirements"></div>
<div class="hq-campus-layout" id="hq-campus-layout">
<div class="hq-stage-column">
<div class="hq-stage" id="hq-stage" tabindex="0" aria-label="Interactive corporate headquarters world">
<div class="hq-hud-top">
<span class="hq-hud-pill"><span class="hq-live-dot is-polling" id="hq-live-dot"></span><span id="hq-live-text">Polling (10s)</span></span>
<button type="button" class="hq-hud-pill" id="meeting-toggle" aria-controls="meeting-panel" aria-expanded="false">Boardroom</button>
<div class="hq-audio-controls" role="group" aria-label="3D campus audio and employee voices">
<button type="button" class="hq-hud-pill hq-audio-btn" id="hq-audio-toggle" aria-pressed="false" title="Mute or unmute worker action sound effects and real-time employee voices">🔊 Sound On</button>
<button type="button" class="hq-cam-btn hq-audio-mixer-btn" id="hq-audio-mixer-btn" aria-controls="hq-audio-popover" aria-expanded="false" title="Audio mixer &amp; employee voice cast">🎚</button>
</div>
<div class="hq-camera-controls" role="group" aria-label="Camera controls">
<button type="button" class="hq-cam-btn" id="hq-zoom-in" title="Zoom in (+)">+</button>
<button type="button" class="hq-cam-btn" id="hq-zoom-out" title="Zoom out (-)">−</button>
<button type="button" class="hq-cam-btn" id="hq-zoom-fit" title="Reset camera (0)">Fit</button>
<button type="button" class="hq-cam-btn" id="hq-expand-btn" title="Toggle expanded view">Expand</button>
</div>
</div>
<div class="hq-audio-popover" id="hq-audio-popover" hidden role="dialog" aria-label="3D Campus Audio and Employee Voices">
<div class="hq-audio-pop-head">
<strong>Campus Audio &amp; Voices</strong>
<button type="button" class="hq-cam-btn" id="hq-audio-popover-close" aria-label="Close audio mixer">×</button>
</div>
<label class="hq-audio-toggle-row"><input type="checkbox" id="hq-sfx-enabled" checked/><span>Worker action sound effects (footsteps, typing, chimes)</span></label>
<label class="hq-audio-toggle-row"><input type="checkbox" id="hq-voice-enabled" checked/><span>Real-time employee voices (Boardroom &amp; 3D chat)</span></label>
<label class="hq-audio-vol-row"><span>Volume <strong id="hq-audio-volume-val">75%</strong></span><input type="range" id="hq-audio-volume" min="0" max="100" value="75"/></label>
<div class="row" style="gap:0.35rem;margin-top:0.35rem;flex-wrap:wrap">
<button type="button" class="chip" id="hq-voice-skip-btn" disabled>Skip speaker</button>
<button type="button" class="chip" id="hq-voice-stop-btn" disabled>Stop speech</button>
</div>
<div class="hq-audio-cast-title">Employee Voice Cast</div>
<div id="hq-audio-cast-list" class="hq-audio-cast-list"><span class="muted">Staff employees to assign unique voices…</span></div>
</div>
<canvas id="hq-3d-canvas" class="hq-3d-canvas" aria-label="Interactive 3D corporate campus"></canvas>
<svg id="iso" viewBox="0 0 820 460" role="img" aria-label="isometric projection of provisioned rooms" hidden></svg>
<svg id="floor" viewBox="0 0 820 500" role="img" aria-label="2D floor plan of provisioned rooms" hidden></svg>
<ul id="room-list" hidden></ul>
<div class="hq-tooltip" id="hq-tooltip" hidden></div>
<div class="hq-3d-hud-panel" id="hq-3d-room-hud" hidden aria-label="Zoomed room details"></div>
<div class="hq-3d-hud-panel" id="hq-3d-worker-hud" hidden aria-label="Direct employee interaction"></div>
<aside class="hq-3d-hud-panel hq-meeting-wide" id="meeting-panel" hidden aria-label="Collaborative Boardroom Brainstorming">
<div class="hq-3d-hud-head">
<h3>Boardroom · Collaborative Brainstorming</h3>
<div class="row" style="gap:0.35rem">
<button type="button" class="chip chip-success" id="meeting-new-btn" hidden>+ New Brainstorming</button>
<button type="button" class="chip" id="meeting-edit-attendees-btn" hidden>Edit Attendees</button>
<button type="button" class="chip" id="meeting-focus">View table</button>
<button type="button" class="chip" id="meeting-hide">Hide</button>
</div>
</div>
<div id="meeting-live-attendees" class="meet-live-attendees" hidden></div>
<div class="meet-two-col">
<div class="hq-3d-hud-body meet-left-col">
<label>Session history<select id="meeting-history"></select></label>
<form id="meeting-form" class="compact" hidden>
<label>Project context (optional — leave blank to brainstorm a new project)<select id="meeting-project"></select></label>
<label>Brainstorming focus / agenda<select id="meeting-agenda">
<option value="">Custom topic or new project idea…</option>
<option>Brainstorm a new project concept, scope, architecture &amp; budget</option>
<option>Review repository dependencies &amp; propose implementation roadmap</option>
<option>Challenge the plan and identify delivery risks &amp; dependencies</option>
<option>Define test coverage, QA gates and acceptance criteria</option>
</select></label>
<input id="meeting-topic" aria-label="Brainstorming topic or project idea" maxlength="300" placeholder="e.g. Build a local-first analytics dashboard with Gemini insights" required/>
<div class="meet-repo-picker-row">
<button type="button" class="chip" id="meeting-browse-repo-btn">📁 Attach Local Folder / 🔒 GitHub Repo…</button>
<span id="meeting-repo-badge" class="muted" style="font-size:0.78rem"></span>
</div>
<div class="meet-attendees-head">
<span>Invite any employees (<span id="meeting-attendee-count">0 / 6 selected</span>)</span>
<div class="row" style="gap:0.3rem">
<button type="button" class="chip" id="meeting-preset-core">Core Team</button>
<button type="button" class="chip" id="meeting-preset-all">Up to 6</button>
<button type="button" class="chip" id="meeting-preset-clear">Clear</button>
</div>
</div>
<input id="meeting-attendee-search" type="search" placeholder="Filter employees by name, role, or department…" aria-label="Filter employees to invite" style="margin:0.15rem 0 0.35rem;font-size:0.8rem"/>
<div id="meeting-attendees-grid" class="meet-attendees-grid"></div>
<label>Max employee turns<select id="meeting-limit"><option value="4">4 turns</option><option value="6" selected>6 turns</option><option value="8">8 turns</option><option value="12">12 turns</option><option value="16">16 turns</option></select></label>
<p class="muted" style="margin:0.15rem 0">Invited employees walk to the 6-seat Conference Room table and respond to you and each other. Jump in as CEO anytime!</p>
<button class="chip active" type="submit" id="meeting-start" disabled>Call Brainstorming Meeting</button>
</form>
<p id="meeting-summary" class="muted"></p>
<div id="meeting-turns" class="meet-turns-scroll" role="log" aria-live="polite"></div>
<form id="meeting-ceo-form" class="meet-ceo-bar" hidden>
<input id="meeting-ceo-input" type="text" maxlength="3000" placeholder="Share your thoughts, ask a question, or steer the brainstorm as CEO…" required/>
<button type="submit" class="chip active" id="meeting-ceo-send">Send &amp; Hear Team</button>
</form>
<p id="meeting-status" class="muted" role="status"></p>
<div class="row" style="gap:0.4rem;flex-wrap:wrap">
<button type="button" class="chip active" id="meeting-resume" hidden>Continue discussion</button>
<button type="button" class="chip chip-success" id="meeting-synthesize-btn" disabled>Synthesize Plan &amp; Dependencies</button>
<button type="button" class="chip" id="meeting-end" hidden>End meeting</button>
</div>
</div>
<div class="meet-right-sidebar" id="meeting-plan-sidebar" aria-label="Meeting summary and start dependencies">
<div class="meet-sidebar-head">
<h4>Meeting Summary &amp; Dependencies</h4>
<span class="muted" style="font-size:0.74rem">Edit budgets &amp; approve in 1 click</span>
</div>
<div id="meeting-plan-editor" class="meet-plan-editor"></div>
<div class="meet-sidebar-actions">
<button type="button" class="chip chip-success" id="meeting-approve-plan-btn" disabled>✓ Approve &amp; Start Project</button>
<button type="button" class="chip active" id="meeting-queue-decisions-btn" disabled>Send to Pending Decisions</button>
</div>
</div>
</div>
</aside>
<div class="hq-3d-live-feed" id="hq-3d-live-feed" aria-label="Real-time business events">
<div class="hq-3d-live-feed-head"><span>Real-Time Business Feed</span><button type="button" class="hq-cam-btn" id="hq-live-feed-toggle">Hide</button></div>
<ul class="hq-3d-live-feed-list" id="hq-3d-live-feed-list"><li class="muted">Standing by for confirmed events…</li></ul>
</div>
<div class="hq-minimap" aria-label="Campus minimap"><svg id="hq-minimap-svg"></svg></div>
<div class="hq-ticker">
<span class="hq-ticker-event" id="hq-ticker-event">Awaiting confirmed events…</span>
<span id="hq-ticker-stats">0 rooms</span>
</div>
</div>
<div class="hq-stage-resizer" id="hq-stage-resizer" title="Drag to resize 3D headquarters height" role="separator" aria-orientation="horizontal"></div>
<div class="hq-legend" aria-label="World legend">
<span class="hq-legend-item"><span class="hq-swatch" style="background:#38bdf8"></span>Work</span>
<span class="hq-legend-item"><span class="hq-swatch" style="background:#34d399"></span>QC Review</span>
<span class="hq-legend-item"><span class="hq-swatch" style="background:#a78bfa"></span>Meeting / Planned</span>
<span class="hq-legend-item"><span class="hq-swatch" style="background:#22d3ee"></span>Cross-dept arc</span>
<span class="hq-legend-item"><span class="hq-swatch" style="background:#f5b942"></span>Needs owner / Warning</span>
<span class="hq-legend-item"><span class="hq-swatch" style="background:#94a3b8"></span>Neutral sprite placeholder</span>
</div>
</div>
<aside id="hq-edit-sidebar" class="hq-edit-sidebar" hidden aria-label="Campus edit mode sidebar">
<div class="hq-edit-sidebar-head">
<div>
<strong>Campus Edit Mode</strong>
<p class="muted" style="margin:0;font-size:0.75rem">Hidden when viewing live</p>
</div>
<button type="button" class="chip" id="hq-edit-sidebar-close">Close ×</button>
</div>
<div class="hq-edit-group">
<div class="hq-edit-group-label">Floorplan &amp; Default 4×4 Hallways</div>
<select id="hq-floor-select" class="hq-select" aria-label="Floorplan selector"></select>
<div class="row" style="margin-top:0.4rem">
<button type="button" class="chip" id="default-floorplan-btn" disabled>Create default floorplan</button>
<button type="button" class="chip" id="hq-architect-toggle" disabled>Architect mode</button>
</div>
</div>
<div class="hq-edit-group">
<div class="hq-edit-group-label">View Mode &amp; Layers</div>
<div class="hq-toolbar-group" role="group" aria-label="Headquarters view">
<button type="button" class="chip active" data-hq-view="3d">3D Campus</button>
<button type="button" class="chip" data-hq-view="iso">Isometric</button>
<button type="button" class="chip" data-hq-view="plan">Plan</button>
<button type="button" class="chip" data-hq-view="list">List</button>
</div>
<div class="hq-toolbar-group" role="group" aria-label="World layers" style="margin-top:0.4rem">
<button type="button" class="chip active" data-hq-layer="furniture">Furniture</button>
<button type="button" class="chip active" data-hq-layer="workers">Staff</button>
<button type="button" class="chip active" data-hq-layer="activity">Activity</button>
<button type="button" class="chip active" data-hq-layer="grid">Grid</button>
<button type="button" class="chip active" data-hq-layer="labels">Labels</button>
<button type="button" class="chip" data-hq-layer="motion">Reduced motion</button>
</div>
</div>
<div class="hq-edit-group hq-3d-controls" id="hq-3d-controls">
<div class="hq-edit-group-label">Camera, Lighting &amp; Stage Size</div>
<div class="hq-toolbar-group" role="group" aria-label="3D Camera presets">
<button type="button" class="chip active" data-hq-3d-preset="orbit">Orbit</button>
<button type="button" class="chip" data-hq-3d-preset="low">Low angle</button>
<button type="button" class="chip" data-hq-3d-preset="aerial">Aerial</button>
<button type="button" class="chip" id="hq-3d-autorotate">Auto-orbit</button>
</div>
<div class="hq-toolbar-group" role="group" aria-label="3D Lighting themes" style="margin-top:0.35rem">
<button type="button" class="chip active" data-hq-3d-theme="cosmic">Cosmic</button>
<button type="button" class="chip" data-hq-3d-theme="dusk">Dusk</button>
<button type="button" class="chip" data-hq-3d-theme="blueprint">Blueprint</button>
</div>
<div class="hq-toolbar-group" role="group" aria-label="3D Viewport size" style="margin-top:0.35rem">
<button type="button" class="chip" data-hq-size="compact">Compact</button>
<button type="button" class="chip active" data-hq-size="standard">Standard</button>
<button type="button" class="chip" data-hq-size="theater">Theater</button>
</div>
<span class="hq-3d-hint">Drag: orbit · Scroll: zoom · Click room: zoom · Click staff: talk</span>
</div>
<div id="hq-architect-panel" class="hq-architect-bar" hidden>
<div class="hq-toolbar" style="margin-bottom:0.4rem">
<strong>Floorplan Architect</strong>
<div class="hq-toolbar-group" role="group" aria-label="Architect tools">
<button type="button" class="chip" data-arch-tool="inspect">Inspect</button>
<button type="button" class="chip active" data-arch-tool="add">Add room</button>
<button type="button" class="chip" data-arch-tool="move">Move room</button>
</div>
</div>
<form id="hq-architect-form">
<div class="hq-architect-grid">
<label>Department<select id="hq-arch-dept"></select></label>
<label>Room type<select id="hq-arch-type"></select></label>
<label>Label<input id="hq-arch-label" placeholder="e.g. Engineering Studio"/></label>
<label>Grid X<input id="hq-arch-x" type="number" min="0" value="0" required/></label>
<label>Grid Y<input id="hq-arch-y" type="number" min="0" value="0" required/></label>
<label>Width<input id="hq-arch-w" type="number" min="1" max="4" value="1" required/></label>
<label>Height<input id="hq-arch-h" type="number" min="1" max="4" value="1" required/></label>
<label>Capacity<input id="hq-arch-cap" type="number" min="0" value="2" required/></label>
<label>Status<select id="hq-arch-status"><option value="active">active</option><option value="planned">planned</option><option value="inactive">inactive</option></select></label>
</div>
<div class="row" style="margin-top:0.5rem">
<button type="submit" class="chip active" id="hq-arch-place-btn" disabled>Place room</button>
<span id="hq-architect-status" class="muted">Click any empty cell to choose coordinates.</span>
</div>
</form>
</div>
</aside>
</div>
</section>
<div>
<section class="glass" id="room-detail" hidden>
<div class="hq-inspector-close-row"><h2 id="room-title">Room</h2><button type="button" class="chip" id="room-detail-close" aria-label="Close room inspector">×</button></div>
<p id="room-purpose" class="muted"></p>
<div id="room-staff-chips" class="hq-staff-chips"></div>
<ul id="room-facts"></ul>
<div id="room-actions" class="row"></div>
</section>
<section class="glass" id="worker-card" hidden>
<div class="hq-inspector-close-row">
<div class="hq-inspector-header" style="margin:0">
<div class="hq-portrait-wrap" id="worker-portrait-host"></div>
<div>
<h2 id="worker-name">Worker</h2>
<p id="worker-headline" class="muted"></p>
</div>
</div>
<button type="button" class="chip" id="worker-card-close" aria-label="Close worker card">×</button>
</div>
<ul id="worker-facts"></ul>
<div id="worker-studio-host"></div>
</section>
</div>
</div>
<section class="glass" id="status" data-domain="home">
<h2>Status</h2>
<div id="status-kpis" class="desk-kpi-grid"></div>
<details class="desk-accordion">
<summary>Raw company state JSON</summary>
<div class="desk-accordion-body"><pre id="status-json">Loading…</pre></div>
</details>
</section>
<section class="glass" id="governance" data-domain="home">
<h2>Governance, policies &amp; delegations</h2>
<p class="muted">Human owner holds root authority. All policy updates require proposal review; delegations enforce explicit action, project, budget, and expiry bounds.</p>
<div id="gov-kpis" class="desk-kpi-grid"></div>
<div id="gov-diff-drawer" class="desk-drawer" hidden>
<div class="desk-drawer-head"><strong>Policy Proposal Diff</strong><button type="button" class="chip" id="gov-diff-close">Close ×</button></div>
<pre id="gov-diff-pre"></pre>
</div>
<h3>Policy proposals</h3>
<ul id="gov-proposals-list"></ul>
<h3>Policy versions &amp; rollback</h3>
<ul id="gov-versions-list"></ul>
<h3>Delegations</h3>
<ul id="gov-delegations-list"></ul>
<div class="desk-accordion-grid">
<details class="desk-accordion">
<summary>Propose policy revision</summary>
<div class="desk-accordion-body">
<form id="gov-policy-form" class="compact">
<label for="gov-policy-reason">Reason</label><input id="gov-policy-reason" placeholder="Update department grant bounds" required/>
<label for="gov-policy-json">Policy document JSON</label><textarea id="gov-policy-json" rows="6" required></textarea>
<div class="row"><button type="submit" class="chip active" data-req-scope="policy.propose" disabled>Submit proposal</button><span id="gov-policy-status" class="muted"></span></div>
</form>
</div>
</details>
<details class="desk-accordion">
<summary>Grant bounded delegation</summary>
<div class="desk-accordion-body">
<form id="gov-delegation-form" class="compact">
<label for="gov-del-grantee">Grantee principal ID</label><input id="gov-del-grantee" placeholder="e.g. engineering:VP Engineering" required/>
<label for="gov-del-actions">Allowed actions (comma-separated)</label><input id="gov-del-actions" value="draft,review" required/>
<label for="gov-del-projects">Allowed projects (comma-separated, explicit IDs)</label><input id="gov-del-projects" placeholder="e.g. flagship-app" required/>
<div class="cfg-grid-2">
<div><label for="gov-del-budget">Budget cap (cents)</label><input id="gov-del-budget" type="number" min="0" value="5000" required/></div>
<div><label for="gov-del-per-action">Per-action cap (cents)</label><input id="gov-del-per-action" type="number" min="0" value="1000" required/></div>
</div>
<label for="gov-del-expires">Expires at</label><input id="gov-del-expires" type="datetime-local" required/>
<div class="row"><button type="submit" class="chip active" data-req-scope="delegation.propose" disabled>Grant delegation</button><span id="gov-delegation-status" class="muted"></span></div>
</form>
</div>
</details>
</div>
</section>
<section class="glass" id="scorecard" data-domain="work">
<h2>CEO scorecard</h2>
<p class="muted">Measured from persisted operations — not simulated.</p>
<div id="scorecard-kpis" class="desk-kpi-grid"></div>
<details class="desk-accordion">
<summary>Raw scorecard JSON</summary>
<div class="desk-accordion-body"><pre id="scorecard-metrics">Loading…</pre></div>
</details>
<h3>Objectives</h3>
<ul id="objective-list"></ul>
<p class="muted" data-org-write-notice>Mutations require organization.write.</p>
<details class="desk-accordion">
<summary>Create objective</summary>
<div class="desk-accordion-body">
<form id="objective-create-form" class="compact">
<h3>Create objective</h3>
<label for="objective-title">Title</label><input id="objective-title" required/>
<label for="objective-due-at">Due at</label><input id="objective-due-at" type="datetime-local" required/>
<label for="objective-division">Division id (optional)</label><select id="objective-division"></select>
<label for="objective-target">Target JSON (optional)</label>
<textarea id="objective-target" placeholder='{"accepted_artifacts": 5}'></textarea>
<button type="submit" class="chip" id="desk-org-create-objective-submit" disabled>Create objective</button><span class="muted"></span>
</form>
</div>
</details>
</section>
<section class="glass" id="repository-work" data-domain="work">
<div class="row" style="align-items:center;gap:0.5rem;flex-wrap:wrap"><h2 style="margin:0">Repository work</h2><button type="button" id="rw-browse-top-btn" class="chip chip-success">📁 Browse Local Drive / 🔒 GitHub Repos…</button><button id="rw-refresh" class="chip">Refresh</button></div>
<p class="muted">Each assignment gets a private Git repository. Only your separate merge action can update main.</p>
<p id="rw-status" role="status" aria-live="polite"></p>
<fieldset id="rw-controls" hidden>
<details class="desk-accordion" id="rw-new">
<summary>Assign a repository</summary>
<form id="rw-form" class="compact desk-accordion-body">
<div class="cfg-grid-2">
<label>Source<select id="rw-source"><option value="local_path">Local Drive Folder</option><option value="github_pat">GitHub Private &amp; Public (PAT)</option><option value="local">Server Local Git</option><option value="github">GitHub App</option></select></label>
<label>Repository / Folder<select id="rw-key" required></select></label>
<label>Project<select id="rw-project"></select></label>
<label>Department<select id="rw-department" required></select></label>
<label>Deliverable<select id="rw-mode"><option value="proposal">Proposal</option><option value="completion">Project completion</option></select></label>
<label>Model budget<select id="rw-budget"><option value="0">Manual editing only</option><option value="100" selected>$1</option><option value="500">$5</option><option value="1000">$10</option><option value="5000">$50</option></select></label>
</div>
<div class="row" style="margin:0.35rem 0"><button type="button" class="chip active" id="rw-browse-btn">📁 Browse Local Drive / 🔒 GitHub Repos…</button></div>
<p class="muted" id="rw-source-note"></p>
<label id="rw-activation" hidden><input type="checkbox" id="rw-activate"/> Activate this department for this project if needed</label>
<label>Brief<select id="rw-brief-preset"></select></label>
<textarea id="rw-brief" aria-label="Assignment brief" maxlength="2500" required></textarea>
<label>Acceptance criteria<select id="rw-criteria-preset"></select></label>
<textarea id="rw-criteria" aria-label="Assignment acceptance criteria" maxlength="2500" required></textarea>
<p id="rw-linked" hidden></p>
<div class="row"><button class="chip active" id="rw-assign">Assign to department</button><button class="chip" type="button" id="rw-reset">Start over</button></div>
</form>
</details>
<label>Assignments<select id="rw-items"></select></label>
<article id="rw-detail" hidden>
<h3 id="rw-title"></h3>
<p class="muted" id="rw-meta"></p>
<p id="rw-summary"></p>
<details class="desk-accordion" id="rw-edit">
<summary>Prepare changes</summary>
<div class="desk-accordion-body">
<label id="rw-file-label" for="rw-file">File</label><select id="rw-file"></select>
<label id="rw-new-file">New file path<input id="rw-path" placeholder="src/example.py"/></label>
<label>Instructions for the department head<textarea id="rw-instructions" maxlength="2500"></textarea></label>
<button class="chip active" id="rw-draft">Request AI draft</button>
<p class="muted">Drafting sends the brief, criteria, selected file and any linked proposal to the department model. QC sends the diff to the Quality model. Only send material these models may process.</p>
<details id="rw-manual"><summary>Edit a file manually</summary>
<textarea id="rw-content" spellcheck="false" aria-label="File content"></textarea>
<button class="chip" id="rw-save">Save private revision</button></details>
</div>
</details>
<div class="row"><h3>Changes against main</h3><span id="rw-phase"></span></div>
<pre id="rw-diff" tabindex="0"></pre>
<p id="rw-findings"></p>
<div class="row">
<button class="chip" id="rw-inspect">Request AI quality review</button>
<button class="chip active" id="rw-approve">Approve this revision</button>
<button class="chip active" id="rw-implement">Assign completion</button>
<button class="chip" id="rw-pr">Open GitHub pull request</button>
<a id="rw-link" target="_blank" rel="noopener noreferrer" hidden>View pull request ↗</a>
<button class="chip chip-success" id="rw-merge">Merge into main</button>
<button class="chip" id="rw-close">Close without merging</button>
</div>
<p class="muted">Quality review inspects the diff. Run the relevant tests separately before approving. Editing clears review and approval.</p>
</article>
</fieldset>
</section>
<section class="glass" id="office-metrics" data-domain="work">
<div class="section-header-row">
<div>
<h2>Office Metrics &amp; Health</h2>
<p class="muted" style="margin:0">Overall office, per-department &amp; individual Harmony, Efficiency, Quality and Readiness measured strictly from confirmed persisted events.</p>
</div>
<div class="row" style="margin:0">
<select id="office-metrics-window" aria-label="Metrics time window">
<option value="7">Last 7 days</option>
<option value="30" selected>Last 30 days</option>
<option value="90">Last 90 days</option>
<option value="0">All time</option>
</select>
<button type="button" class="chip" id="office-metrics-refresh">Refresh</button>
</div>
</div>
<div class="row" style="margin:0.45rem 0 0.7rem;justify-content:space-between;align-items:center">
<div class="row" style="margin:0" role="tablist" aria-label="Office metrics scope">
<button type="button" class="chip active" data-om-view="overview">Overview (All)</button>
<button type="button" class="chip" data-om-view="departments">By Department</button>
<button type="button" class="chip" data-om-view="employees">Individual Staff</button>
</div>
<span id="office-metrics-status" class="muted" style="font-size:0.8rem">Loading confirmed event metrics…</span>
</div>
<div id="office-metrics-kpis" class="om-kpi-grid"></div>
<div class="om-split-grid">
<div id="office-metrics-depts-pane" class="om-pane">
<h3>Per-Department Metrics</h3>
<div id="office-metrics-depts" class="om-list"></div>
</div>
<div id="office-metrics-staff-pane" class="om-pane">
<div class="row" style="justify-content:space-between;align-items:center;margin-bottom:0.45rem">
<h3 style="margin:0">Individual Staff Metrics</h3>
<select id="office-metrics-dept-filter" aria-label="Filter staff metrics by department" style="max-width:13rem"></select>
</div>
<div id="office-metrics-staff" class="om-list"></div>
</div>
</div>
</section>
<section class="glass" id="projects" data-domain="work">
<div class="section-header-row">
<div>
<h2>Projects</h2>
<p class="muted" style="margin:0">Launch governed projects end-to-end in one guided wizard, or use advanced manual forms below.</p>
</div>
<button type="button" class="chip chip-success" id="projects-open-wizard-btn" data-open-project-wizard="1" disabled>+ Launch Project &amp; Proposal Wizard</button>
</div>
<ul id="project-list"></ul>
<div id="project-detail-drawer" class="desk-drawer" hidden></div>
<div class="desk-accordion-grid">
<details class="desk-accordion">
<summary>Enroll new software or hardware project</summary>
<div class="desk-accordion-body">
<form id="project-enroll-form" class="compact">
<div class="cfg-grid-2">
<div><label for="enroll-project-id">Project ID</label><input id="enroll-project-id" placeholder="e.g. robotics-controller" required/></div>
<div><label for="enroll-project-domain">Domain</label><select id="enroll-project-domain"><option value="software">Software</option><option value="hardware">Hardware / Embedded</option></select></div>
<div id="enroll-project-platform-wrap" hidden><label for="enroll-project-platform">Hardware platform</label><select id="enroll-project-platform"><option value="esp32">ESP32</option><option value="raspberry-pi">Raspberry Pi</option><option value="rockpro64">RockPro64</option><option value="generic-sbc">Generic SBC</option></select></div>
<div><label for="enroll-project-class">Classification</label><select id="enroll-project-class"><option value="internal">internal</option><option value="public">public</option><option value="restricted">restricted</option></select></div>
</div>
<label for="enroll-project-brief">Project brief</label><textarea id="enroll-project-brief" placeholder="Goals, scope, deliverables…" required></textarea>
<div class="row"><button type="submit" class="chip active" data-req-scope="project.enroll" disabled>Enroll project</button><span id="project-enroll-status" class="muted"></span></div>
</form>
</div>
</details>
<details class="desk-accordion" id="dispatch-accordion">
<summary>Dispatch brief to department heads</summary>
<div class="desk-accordion-body">
<form id="dispatch-form" class="compact">
<h3>Dispatch brief to heads</h3>
<label for="dispatch-project">Project</label><select id="dispatch-project" required></select>
<label for="dispatch-brief-template">Brief template</label>
<select id="dispatch-brief-template"><option value="">Custom / free text</option></select>
<label for="dispatch-brief">Brief</label><textarea id="dispatch-brief" required></textarea>
<label for="dispatch-criteria-template">Acceptance criteria template</label>
<select id="dispatch-criteria-template"><option value="">Custom / free text</option></select>
<label for="dispatch-criteria">Acceptance criteria</label><textarea id="dispatch-criteria" required></textarea>
<div id="dispatch-dept-list" class="dispatch-dept-list"></div>
<details><summary id="dispatch-total">No departments selected</summary>
<label for="dispatch-budgets">Department budgets in cents</label>
<textarea id="dispatch-budgets" readonly></textarea></details>
<p id="dispatch-scope-notice" class="muted">Mutations require project.enroll.</p>
<div class="row" role="group" aria-label="Dispatch actions">
<button type="button" class="chip" id="dispatch-recommend-btn" disabled>Recommend for this project</button>
<button type="submit" class="chip" id="dispatch-submit-btn" disabled>Dispatch</button>
</div>
<details id="dispatch-valid-values"><summary>Valid values</summary>
<pre id="dispatch-valid-values-body" class="muted">Load a project id to see templates, presets, and department status.</pre>
</details>
<p id="dispatch-status" class="muted"></p>
</form>
</div>
</details>
</div>
<h3>Local candidates</h3>
<p class="muted">Folders under local repos/ on the host. Enroll creates a company project (id = folder name).</p>
<ul id="local-repo-list"></ul>
</section>
<section class="glass" id="cross-department" data-domain="work">
<h2>Cross-department requests</h2>
<p class="muted">Governed work between departments. List is scoped to the delivering head or CEO.</p>
<ul id="cross-dept-list"></ul>
<p class="muted" data-org-write-notice>Mutations require organization.write.</p>
<details class="desk-accordion">
<summary>Create cross-department request</summary>
<div class="desk-accordion-body">
<form id="cross-dept-create-form" class="compact">
<h3>Create request</h3>
<div class="cfg-grid-2">
<div><label for="xd-project">Project</label><select id="xd-project" required></select></div>
<div><label for="xd-requesting">Requesting department</label><select id="xd-requesting" required></select></div>
<div><label for="xd-delivering">Delivering department</label><select id="xd-delivering" required></select></div>
<div><label for="xd-subject">Subject</label><input id="xd-subject" required/></div>
<div><label for="xd-budget-owner">Budget owner</label><input id="xd-budget-owner" required/></div>
<div><label for="xd-budget">Budget cents</label><input id="xd-budget" value="0" type="number" min="0" required/></div>
<div><label for="xd-due">Due at</label><input id="xd-due" type="datetime-local" required/></div>
<div><label for="xd-escalation">Escalation path</label><input id="xd-escalation" value="owner" required/></div>
</div>
<div class="cfg-grid-2">
<label>Request template<select id="xd-template"></select></label>
<label>Acceptance criteria template<select id="xd-criteria"></select></label>
</div>
<label for="xd-brief">Brief</label><textarea id="xd-brief" required></textarea>
<label for="xd-accept">Acceptance criteria</label><textarea id="xd-accept" required></textarea>
<button type="submit" class="chip" id="desk-org-create-cross-dept-submit" disabled>Create request</button><span class="muted"></span>
</form>
</div>
</details>
</section>
<section class="glass" id="corporate-upgrades" data-domain="work">
<h2>Corporate upgrades</h2>
<p class="muted">Industry packs are templates. Divisions remain proposals until the CEO activates them. Facilities expansions bind new rooms to accepted project growth.</p>
<h3>Industry packs</h3><ul id="industry-pack-list"></ul>
<h3>Divisions</h3><ul id="division-list"></ul>
<h3>Facilities &amp; room expansions</h3><ul id="facilities-expansions-list"></ul>
<p class="muted" data-org-write-notice>Mutations require organization.write.</p>
<details class="desk-accordion">
<summary>Propose new division from industry pack</summary>
<div class="desk-accordion-body">
<form id="division-proposal-form" class="compact">
<h3>Propose division</h3>
<div class="cfg-grid-2">
<div><label for="division-pack-id">Industry pack id</label><select id="division-pack-id" required></select></div>
<div><label for="division-name">Division name</label><input id="division-name" required/></div>
<div><label for="division-mode">Mode</label>
<select id="division-mode"><option value="minimal">Minimal</option><option value="full">Full</option></select></div>
</div>
<button type="submit" class="chip" id="desk-org-propose-division-submit" disabled>Propose</button><span class="muted"></span>
</form>
</div>
</details>
</section>
<section class="glass" id="recruiting-office" data-domain="people">
<div class="section-header-row">
<div>
<h2>AI Recruiting Office</h2>
<p class="muted" style="margin:0">Auto-generate tailored job candidates using the best available active AI model, customize their name, 3D sprite appearance, personality traits, and skills, then hire them directly into any open role.</p>
</div>
<span class="desk-badge neutral" id="recruiting-model-badge">Checking AI models…</span>
</div>
<p class="muted" id="recruiting-gate-notice" hidden></p>
<form id="recruiting-generate-form" class="compact">
<div class="rec-gen-row">
<div>
<label for="recruiting-opening-select">Target job opening</label>
<select id="recruiting-opening-select"><option value="">Loading openings…</option></select>
</div>
<div>
<label for="recruiting-model-select">AI Model</label>
<select id="recruiting-model-select"><option value="">Auto — Best Available (Failover)</option></select>
</div>
<div>
<label for="recruiting-count">Applicants</label>
<select id="recruiting-count"><option value="1">1</option><option value="2">2</option><option value="3" selected>3</option><option value="4">4</option><option value="5">5</option></select>
</div>
<div>
<label for="recruiting-focus">Desired traits / focus (optional)</label>
<input id="recruiting-focus" placeholder="e.g. systems thinker, playful designer, Rust expert…"/>
</div>
<button type="submit" class="chip active" id="recruiting-generate-btn" data-req-scope="organization.write" disabled>Generate AI Candidates</button>
</div>
<div class="row" style="justify-content:space-between;align-items:center;margin:0.5rem 0 0;gap:0.5rem">
<div class="row" style="margin:0;gap:0.5rem;align-items:center">
<button type="button" class="chip chip-success" id="recruiting-quick-hire-all-btn" data-req-scope="organization.write" disabled>Quick Hire All Available Seats</button>
<button type="button" class="chip active" id="recruiting-fill-all-open-btn" data-req-scope="organization.write" disabled>Fill All Open Positions</button>
<span id="recruiting-operating-summary" class="muted" style="font-size:0.79rem"></span>
</div>
<div class="row" style="margin:0" role="group" aria-label="Candidate filter">
<button type="button" class="chip active" data-rec-filter="applicant">Applicants</button>
<button type="button" class="chip" data-rec-filter="hired">Hired</button>
<button type="button" class="chip" data-rec-filter="all">All</button>
</div>
</div>
<div id="recruiting-status" class="muted" style="font-size:0.82rem;margin-top:0.35rem"></div>
</form>
<div id="recruiting-customizer" class="desk-drawer" hidden>
<div class="desk-drawer-head">
<strong>Customize Candidate &amp; Assign Job Opening</strong>
<button type="button" class="chip" id="rec-cancel-btn">Close ×</button>
</div>
<div class="rec-customizer-grid">
<div>
<div class="row" style="margin-bottom:0.6rem;align-items:center">
<div class="rec-cand-portrait" id="rec-preview-portrait"></div>
<div>
<strong style="font-size:0.88rem">3D Sprite Appearance</strong>
<p class="muted" style="margin:0.15rem 0 0;font-size:0.78rem">Customize body, palette &amp; accessories — rendered live in 3D HQ upon hire.</p>
</div>
</div>
<div id="rec-sprite-controls"></div>
</div>
<div>
<div class="cfg-grid-2">
<div><label for="rec-edit-name">Display name</label><input id="rec-edit-name" required/></div>
<div><label for="rec-edit-seniority">Seniority</label><select id="rec-edit-seniority"><option value="early-career">early-career</option><option value="mid">mid</option><option value="senior">senior</option><option value="staff">staff</option><option value="executive">executive</option></select></div>
<div><label for="rec-edit-headline">Headline / Role specialty</label><input id="rec-edit-headline"/></div>
<div><label for="rec-edit-comm">Communication style</label><input id="rec-edit-comm"/></div>
</div>
<label for="rec-edit-bio">Bio &amp; background</label>
<textarea id="rec-edit-bio" rows="2"></textarea>
<div class="cfg-grid-2">
<div><label for="rec-edit-traits">Personality traits (comma-separated)</label><input id="rec-edit-traits" placeholder="analytical, collaborative, pragmatic"/></div>
<div><label for="rec-edit-skills">Skills (comma-separated)</label><input id="rec-edit-skills" placeholder="Python, Distributed Systems, Testing"/></div>
</div>
<label for="rec-edit-work">Work style</label>
<input id="rec-edit-work"/>
<label for="rec-edit-opening">Assign to job opening</label>
<select id="rec-edit-opening"></select>
<label><input type="checkbox" id="rec-edit-head"/> Appoint as Department Head (if seat is vacant)</label>
<div class="row" style="margin-top:0.55rem">
<button type="button" class="chip" id="rec-save-btn">Save Customizations</button>
<button type="button" class="chip chip-success" id="rec-hire-btn">Hire into Selected Opening</button>
<span id="rec-edit-status" class="muted" style="font-size:0.82rem"></span>
</div>
</div>
</div>
</div>
<div id="recruiting-candidates-grid" class="rec-cand-grid"></div>
</section>
<section class="glass" id="people" data-domain="work people">
<h2>People</h2>
<ul id="people-list"></ul>
<div id="people-dev-drawer" class="desk-drawer" hidden></div>
<p class="muted" data-org-write-notice>Mutations require organization.write.</p>
<div class="row">
<button type="button" class="chip" id="staffing-scan-btn" disabled>Scan staffing gaps</button>
<span id="staffing-scan-status" class="muted"></span>
<button type="button" class="chip" id="schedule-training-btn" data-req-scope="organization.read" disabled>Schedule overdue training</button>
<span id="schedule-training-status" class="muted"></span>
</div>
<details class="desk-accordion">
<summary>Hire employee</summary>
<div class="desk-accordion-body">
<form id="hire-employee-form" class="compact">
<div class="cfg-grid-2">
<div><label for="hire-emp-id">Employee ID</label><input id="hire-emp-id" placeholder="e.g. dev-aria" required/></div>
<div><label for="hire-emp-name">Display name</label><input id="hire-emp-name" placeholder="e.g. Aria Chen" required/></div>
<div><label for="hire-emp-pos">Position ID</label><input id="hire-emp-pos" placeholder="e.g. engineering:Developer" required/></div>
<div><label for="hire-emp-seniority">Seniority</label><select id="hire-emp-seniority"><option value="early-career">early-career</option><option value="mid">mid</option><option value="senior">senior</option><option value="staff">staff</option><option value="executive">executive</option></select></div>
</div>
<label for="hire-emp-bg">Background</label><input id="hire-emp-bg" placeholder="Role summary and domain background" required/>
<div class="row"><button type="submit" class="chip active" data-req-scope="organization.read" disabled>Hire employee</button><span id="hire-employee-status" class="muted"></span></div>
</form>
</div>
</details>
<h3>Pending promotions</h3><ul id="promotion-list"></ul>
<h3>Pending staffing proposals</h3><ul id="staffing-proposal-list"></ul>
</section>
<section class="glass" id="departments" data-domain="people"><h2>Organization</h2>
<p class="muted">Catalog, persisted seat status, and roster. Vacant and dormant seats are not active workers.</p>
<ul id="org-list"></ul>
<p id="org-scope-notice" class="muted" data-org-write-notice>Mutations require organization.write.</p>
<div class="desk-accordion-grid">
<details class="desk-accordion" id="custom-dept-accordion" open>
<summary>Custom Department Builder (Context, Rules, Goals &amp; Chain of Command)</summary>
<div class="desk-accordion-body">
<div class="custom-dept-grid">
<form id="create-department-form" class="compact">
<h3 id="desk-dept-form-heading">Create custom department</h3>
<div class="cfg-grid-2">
<div><label for="desk-dept-name">Name</label><input id="desk-dept-name" placeholder="e.g. AI Research Lab" required/></div>
<div><label for="desk-dept-id">Id</label><input id="desk-dept-id" placeholder="e.g. ai-research" required/></div>
<div><label for="desk-dept-head">Head title</label><input id="desk-dept-head" placeholder="e.g. Chief Research Officer" required/></div>
<div><label for="desk-dept-room">Room type</label><input id="desk-dept-room" value="research" required/></div>
<div><label for="desk-dept-parent">Reports to (Chain of Command)</label><select id="desk-dept-parent"><option value="">Executive / Root (Top-Level)</option></select></div>
<div><label for="desk-dept-escalation">Escalation path</label><select id="desk-dept-escalation"><option value="owner">Human Owner (Root)</option><option value="seat:executive">Executive Seat (CEO)</option></select></div>
</div>
<label for="desk-dept-mission">Mission</label><input id="desk-dept-mission" placeholder="Core mandate and ownership scope" required/>
<label for="desk-dept-context">Custom department context &amp; charter (scoped task data)</label>
<textarea id="desk-dept-context" rows="2" placeholder="Injected safely as department context into Boardroom, Recruiting &amp; Repo Drafting prompts (never overrides root policy)…"></textarea>
<div class="cfg-grid-2">
<div><label for="desk-dept-rules">Operating rules &amp; guardrails (1 per line)</label><textarea id="desk-dept-rules" rows="3" placeholder="Cite exact file paths &amp; tests&#10;Never bypass independent QC"></textarea></div>
<div><label for="desk-dept-goals">Department goals &amp; KPIs (1 per line)</label><textarea id="desk-dept-goals" rows="3" placeholder="Publish 2 cost/quality benchmarks/mo&#10;Maintain &gt;=95% QC pass rate"></textarea></div>
</div>
<div class="cfg-grid-2">
<div><label for="desk-dept-positions">Starter positions to auto-seed (comma-separated)</label><input id="desk-dept-positions" placeholder="Principal Researcher, Evaluation Engineer"/></div>
<div><label for="desk-dept-accent">3D HQ room accent color (optional)</label><input id="desk-dept-accent" type="color" value="#38bdf8"/></div>
</div>
<div class="row" style="margin:0.35rem 0;gap:0.9rem;flex-wrap:wrap">
<label for="desk-dept-active"><input type="checkbox" id="desk-dept-active" checked/> Initially active</label>
<label for="desk-dept-auto-place"><input type="checkbox" id="desk-dept-auto-place" checked/> Auto-place office in 4×4 HQ floorplan</label>
</div>
<div class="row">
<button type="submit" class="chip active" id="desk-org-create-dept-submit" disabled>Create department</button>
<button type="button" class="chip" id="desk-dept-cancel-edit" hidden>Cancel edit</button>
<span class="muted"></span>
</div>
</form>
<aside class="custom-dept-preview">
<h4>Live Chain of Command</h4>
<div id="desk-dept-coc-tree" class="coc-tree"></div>
<p class="muted" style="font-size:0.78rem;margin-top:0.6rem">Custom department context &amp; rules are versioned in <code>department_revisions</code> and stay strictly subordinate to Owner Root Policy, budget caps, and independent QC gates.</p>
</aside>
</div>
<form id="reorder-departments-form" class="compact" style="margin-top:0.85rem">
<h3>Reorder departments</h3>
<label for="desk-reorder-items">Items JSON</label>
<textarea id="desk-reorder-items" placeholder='[{"id":"engineering","display_order":10},{"id":"art","display_order":5}]' required></textarea>
<button type="submit" class="chip" id="desk-org-reorder-submit" disabled>Reorder</button><span class="muted"></span>
</form>
</div>
</details>
<details class="desk-accordion">
<summary>Appoint or vacate department head</summary>
<div class="desk-accordion-body">
<form id="appoint-head-form" class="compact">
<h3>Appoint department head</h3>
<label for="desk-appoint-department">Department id</label><select id="desk-appoint-department" required></select>
<label for="desk-appoint-principal">Principal id</label><input id="desk-appoint-principal" required/>
<button type="submit" class="chip" id="desk-org-appoint-head-submit" disabled>Appoint head</button><span class="muted"></span>
</form>
<form id="vacate-head-form" class="compact">
<h3>Vacate department head</h3>
<label for="desk-vacate-department">Department id</label><select id="desk-vacate-department" required></select>
<button type="submit" class="chip" id="desk-org-vacate-head-submit" disabled>Vacate head</button><span class="muted"></span>
</form>
</div>
</details>
<details class="desk-accordion">
<summary>Positions &amp; staff assignments</summary>
<div class="desk-accordion-body">
<form id="assign-position-form" class="compact">
<h3>Assign position</h3>
<label for="desk-position-id">Position id</label><select id="desk-position-id" required></select>
<label for="desk-position-principal">Principal id</label><input id="desk-position-principal" required/>
<label for="desk-position-reports-to">Reports-to seat id (optional)</label>
<select id="desk-position-reports-to"></select>
<button type="submit" class="chip" id="desk-org-assign-position-submit" disabled>Assign position</button><span class="muted"></span>
</form>
<form id="release-assignment-form" class="compact">
<h3>Release assignment</h3>
<label for="desk-release-assignment">Assignment id</label><select id="desk-release-assignment" required></select>
<button type="submit" class="chip" id="desk-org-release-assignment-submit" disabled>Release assignment</button><span class="muted"></span>
</form>
<form id="create-position-form" class="compact">
<h3>Create position</h3>
<label for="desk-create-pos-dept">Department id</label><select id="desk-create-pos-dept" required></select>
<label for="desk-create-pos-title">Title</label><input id="desk-create-pos-title" required/>
<button type="submit" class="chip" id="desk-org-create-position-submit" disabled>Create position</button><span class="muted"></span>
</form>
</div>
</details>
</div>
</section>
<section class="glass" id="head-inbox" data-domain="people"><h2>Head inbox</h2>
<p class="muted">Open dispatches returned for this authenticated principal.</p>
<ul id="head-inbox-list"></ul>
</section>
<section class="glass" id="budget" data-domain="money"><h2>Finance</h2>
<p class="muted">Persisted finance totals and lists; create invoice, provider invoice, adjustment, and period below. API amounts are cents; display is USD.</p>
<p id="finance-load-error" class="muted" hidden></p>
<p id="finance-scope-notice" class="muted">Mutations require company.pause.</p>
<h3>Overview</h3>
<div id="finance-overview" class="muted">Loading…</div>
<h3>Invoices</h3>
<ul id="finance-invoice-list"></ul>
<h3>Provider invoices</h3>
<ul id="finance-provider-invoice-list"></ul>
<h3>Adjustments</h3>
<ul id="finance-adjustment-list"></ul>
<h3>Periods</h3>
<ul id="finance-period-list"></ul>
<div class="desk-accordion-grid">
<details class="desk-accordion">
<summary>Invoices &amp; budget periods</summary>
<div class="desk-accordion-body">
<form id="finance-invoice-form" class="compact">
<h3>Create invoice</h3>
<label for="desk-finance-invoice-start">Period start</label>
<input id="desk-finance-invoice-start" type="datetime-local" required/>
<label for="desk-finance-invoice-end">Period end</label>
<input id="desk-finance-invoice-end" type="datetime-local" required/>
<div class="row">
<button type="button" class="chip" id="desk-finance-invoice-month" disabled>This calendar month</button>
<button type="submit" class="chip" id="desk-finance-invoice-submit" disabled>Create invoice</button>
<span class="muted" id="finance-invoice-status"></span>
</div>
</form>
<form id="finance-period-form" class="compact">
<h3>Set budget period</h3>
<label for="desk-finance-period-start">Start</label>
<input id="desk-finance-period-start" type="datetime-local" required/>
<label for="desk-finance-period-end">End</label>
<input id="desk-finance-period-end" type="datetime-local" required/>
<label for="desk-finance-period-limit">Limit cents</label>
<input id="desk-finance-period-limit" type="number" min="0" step="1" value="500000" required/>
<div class="row">
<button type="button" class="chip" id="desk-finance-period-30d" disabled>Next 30 days</button>
<button type="submit" class="chip" id="desk-finance-period-submit" disabled>Set period</button>
<span class="muted" id="finance-period-status"></span>
</div>
</form>
</div>
</details>
<details class="desk-accordion">
<summary>Provider invoices, CSV import &amp; allocations</summary>
<div class="desk-accordion-body">
<form id="finance-provider-invoice-form" class="compact">
<h3>Provider invoice</h3>
<label for="desk-finance-provider-name">Provider</label>
<input id="desk-finance-provider-name" required/>
<label for="desk-finance-provider-external-id">External id</label>
<input id="desk-finance-provider-external-id" required/>
<label for="desk-finance-provider-total">Total cents</label>
<input id="desk-finance-provider-total" type="number" min="0" step="1" required/>
<label for="desk-finance-provider-issued">Issued at</label>
<input id="desk-finance-provider-issued" type="datetime-local" required/>
<label for="desk-finance-provider-note">Note (optional)</label>
<input id="desk-finance-provider-note"/>
<button type="submit" class="chip" id="desk-finance-provider-invoice-submit" disabled>Create provider invoice</button>
<span class="muted" id="finance-provider-invoice-status"></span>
</form>
<form id="finance-provider-invoice-allocate-form" class="compact">
<h3>Allocate provider invoice</h3>
<label for="desk-finance-provider-invoice-select">Provider invoice</label>
<select id="desk-finance-provider-invoice-select" required></select>
<label for="desk-finance-provider-billed-cost">Billed cost</label>
<select id="desk-finance-provider-billed-cost" required></select>
<label for="desk-finance-provider-allocated">Allocated cents</label>
<input id="desk-finance-provider-allocated" type="number" min="0" step="1" required/>
<button type="submit" class="chip" id="desk-finance-provider-allocate-submit" disabled>Allocate</button>
<span class="muted" id="finance-provider-allocate-status"></span>
</form>
<form id="finance-provider-csv-form" class="compact">
<h3>Import provider invoices (CSV)</h3>
<label for="desk-finance-provider-csv">CSV (provider,external_id,total_cents,issued_at,note)</label>
<textarea id="desk-finance-provider-csv" placeholder="provider,external_id,total_cents,issued_at,note&#10;openai,inv-2026-09,1250,2026-09-14T00:00:00+00:00,September usage" required></textarea>
<button type="submit" class="chip" id="desk-finance-provider-csv-submit" disabled>Import CSV</button>
<span class="muted" id="finance-provider-csv-status"></span>
</form>
</div>
</details>
<details class="desk-accordion">
<summary>Post credit, refund or void adjustment</summary>
<div class="desk-accordion-body">
<form id="finance-adjustment-form" class="compact">
<h3>Post adjustment</h3>
<label for="desk-finance-adjustment-kind">Kind</label>
<select id="desk-finance-adjustment-kind">
<option value="partial_credit">partial_credit</option>
<option value="refund">refund</option>
<option value="void">void</option>
</select>
<label for="desk-finance-billed-cost">Creditable billed cost</label>
<select id="desk-finance-billed-cost" required></select>
<label for="desk-finance-adjustment-amount">Amount cents (partial_credit / refund)</label>
<input id="desk-finance-adjustment-amount" type="number" min="1" step="1"/>
<label for="desk-finance-adjustment-reason">Reason</label>
<input id="desk-finance-adjustment-reason" required/>
<button type="submit" class="chip" id="desk-finance-adjustment-submit" disabled>Post adjustment</button>
<span class="muted" id="finance-adjustment-status"></span>
</form>
</div>
</details>
</div>
</section>
<section class="glass" id="intelligence" data-domain="more">
<h2>Intelligence</h2>
<p class="muted">Impact briefs from sourced HTTPS signals (no auto-publish; external content is task data only).</p>
<h3>Impact briefs</h3>
<ul id="intelligence-list"></ul>
<h3>Sourced signals</h3>
<ul id="intelligence-signals-list"></ul>
<div class="desk-accordion-grid">
<details class="desk-accordion">
<summary>Ingest sourced HTTPS signal</summary>
<div class="desk-accordion-body">
<form id="intelligence-signal-form" class="compact">
<label for="sig-source">HTTPS source URL</label><input id="sig-source" type="url" placeholder="https://example.org/release-notes" required/>
<label for="sig-title">Title</label><input id="sig-title" placeholder="Major SDK release note" required/>
<label for="sig-published">Published at</label><input id="sig-published" type="datetime-local" required/>
<label for="sig-summary">Summary</label><textarea id="sig-summary" placeholder="Factual summary of observed change" required></textarea>
<div class="row"><button type="submit" class="chip active" data-req-scope="intelligence.ingest" disabled>Ingest signal</button><span id="intelligence-signal-status" class="muted"></span></div>
</form>
</div>
</details>
<details class="desk-accordion">
<summary>Create impact brief from signal</summary>
<div class="desk-accordion-body">
<form id="intelligence-brief-form" class="compact">
<div class="cfg-grid-2">
<div><label for="brief-signal-id">Signal ID</label><input id="brief-signal-id" required/></div>
<div><label for="brief-project-id">Project ID</label><select id="brief-project-id" required></select></div>
<div><label for="brief-cost">Estimated cost (cents)</label><input id="brief-cost" type="number" min="0" value="0"/></div>
<div><label for="brief-authority">Authority</label><input id="brief-authority" value="ceo" required/></div>
</div>
<label for="brief-summary">Affected summary</label><textarea id="brief-summary" required></textarea>
<label for="brief-action">Recommended action</label><textarea id="brief-action" required></textarea>
<div class="row"><button type="submit" class="chip active" data-req-scope="intelligence.ingest" disabled>Create impact brief</button><span id="intelligence-brief-status" class="muted"></span></div>
</form>
</div>
</details>
</div>
</section>
<section class="glass" id="ota-updates-panel" data-domain="more">
<div class="section-header-row" style="align-items:center;justify-content:space-between;flex-wrap:wrap;gap:0.5rem">
<div>
<h2 style="margin:0">Software Updates (OTA)</h2>
<p class="muted" style="margin:0.2rem 0 0">Check the signed-checksum FS-Tech manifest, verify SHA-256 package integrity, automatically back up <code>company.db</code>, and launch the native upgrade installer.</p>
</div>
<div class="row" style="gap:0.45rem;flex-wrap:wrap">
<button type="button" class="chip active" id="ota-check-btn">Check for Updates</button>
<button type="button" class="chip" id="ota-download-btn" disabled>Download &amp; Verify SHA-256</button>
<button type="button" class="chip chip-success" id="ota-apply-btn" disabled>Backup DB &amp; Install Update</button>
</div>
</div>
<div id="ota-status-summary" style="margin-top:0.75rem"><p class="muted">Loading OTA update status…</p></div>
<div id="ota-hosted-notice" class="ota-hosted-notice" hidden></div>
<div id="ota-release-notes" class="ota-notes-box" hidden></div>
<div style="margin-top:0.75rem">
<label for="ota-artifact-select" style="display:block;font-size:0.82rem;margin-bottom:0.25rem">Release package</label>
<select id="ota-artifact-select" style="width:100%;max-width:34rem" disabled><option value="">Check for updates to load release packages…</option></select>
<div id="ota-artifact-meta" class="muted" style="font-size:0.78rem;margin-top:0.3rem"></div>
</div>
<div id="ota-auth-box" class="ota-auth-box" hidden></div>
<div id="ota-downloaded-box" hidden></div>
<p id="ota-feedback" class="ota-feedback" role="status" aria-live="polite"></p>
</section>
<section class="glass" id="diagnostics" data-domain="more"><h2>Diagnostics</h2>
<p class="muted">Live probes, remote worker hosts, and maintenance tools. Missing endpoints show unavailable — nothing is invented.</p>
<div class="row">
<button type="button" class="chip" id="diag-refresh">Refresh diagnostics</button>
<button type="button" class="chip" id="ops-prune-idempotency-btn" data-req-scope="company.pause" disabled>Prune stale idempotency keys (30d+)</button>
<span id="ops-prune-status" class="muted"></span>
</div>
<div id="diag-blocks"></div>
<h3>Remote worker hosts</h3>
<ul id="worker-hosts-list"></ul>
<details class="desk-accordion">
<summary>Register remote worker host</summary>
<div class="desk-accordion-body">
<form id="worker-host-form" class="compact">
<div class="cfg-grid-2">
<div><label for="wh-label">Host label</label><input id="wh-label" placeholder="e.g. build-node-mac-studio" required/></div>
<div><label for="wh-url">HTTPS Origin URL</label><input id="wh-url" type="url" placeholder="https://worker.tailnet.ts.net" required/></div>
</div>
<div class="row"><button type="submit" class="chip active" data-req-scope="company.pause" disabled>Register host</button><span id="worker-host-status" class="muted"></span></div>
</form>
</div>
</details>
</section>
<section class="glass" id="activity" data-domain="more"><h2>Activity</h2><ul id="activity-list"></ul></section>
<section class="glass" id="pairing" data-domain="more">
<h2>Phone pairing</h2>
<p class="muted">Issues a one-time QR. The companion redeems it for a scoped device token — never the root owner token. Tailscale join material is returned only on redeem when FS_CORP_TAILSCALE_AUTHKEY is set on the host.</p>
<div class="row" id="owner-token-row">
<label for="owner-token-input" class="muted">Owner token (stored only in this browser)</label>
<input id="owner-token-input" type="password" autocomplete="off" placeholder="Paste owner token, then Save" style="flex:1;min-width:12rem"/>
<button type="button" class="chip" id="owner-token-save">Save</button>
</div>
<p id="owner-token-status" class="muted"></p>
<div class="row" id="pair-levels" role="group" aria-label="Access level"></div>
<p id="pair-level-summary" class="muted"></p>
<p id="pair-remote-status" class="muted"></p>
<div class="row">
<button type="button" class="chip" id="pair-btn">Create pairing QR</button>
</div>
<div id="pair-qr" class="muted">No active pairing ticket.</div>
<p id="pair-url" class="muted"></p>
<h3>Paired devices</h3>
<ul id="pair-devices" class="muted"></ul>
</section>
<section class="glass" id="agent-routing" data-domain="apis">
<h2>Agent APIs, Dollar Usage Limits &amp; Role Routing</h2>
<p class="muted">Active keys saved in the native <strong>FS-Corporation API Manager</strong> (local <code>0600</code> <code>secrets.env</code>) or host environment are detected automatically — click <strong>Auto-assign roles from active keys</strong> to configure models and wire all departments &amp; roles with zero typing. Raw API keys never enter SQLite or browser state.</p>
<p id="agent-routing-scope-notice" class="muted">Editing agent APIs and role assignments requires the <code>model.assign</code> scope.</p>
<div class="row" role="tablist" aria-label="Agent API sub-tabs" style="margin-bottom:0.75rem">
<button type="button" class="chip active" data-api-subtab="limits">Dollar Limits &amp; Usage</button>
<button type="button" class="chip" data-api-subtab="profiles">Model Profiles &amp; Presets</button>
<button type="button" class="chip" data-api-subtab="routing">Role Routing Matrix</button>
</div>
<div data-api-pane="limits">
<div class="cfg-card" id="agent-active-keys-banner" style="margin-bottom:0.75rem">
<div class="cfg-card-head">
<div>
<strong>Active API keys detected</strong>
<div id="agent-active-keys-list" class="row" style="margin-top:0.35rem;gap:0.4rem;flex-wrap:wrap"></div>
</div>
<div class="row" style="gap:0.4rem;flex-wrap:wrap">
<button type="button" class="chip active" id="agent-auto-assign-btn" data-model-assign="1" disabled>Auto-assign roles from active keys</button>
<button type="button" class="chip" id="agent-auto-assign-overwrite-btn" data-model-assign="1" disabled>Re-assign all (overwrite)</button>
<button type="button" class="chip" id="agent-repair-models-btn" data-model-assign="1" disabled>Repair retired models</button>
<button type="button" class="chip" id="agent-sync-keys-btn">Refresh keys</button>
</div>
</div>
<div id="agent-auto-assign-status" class="muted" style="font-size:0.84rem;margin-top:0.35rem"></div>
</div>
<h3>Simple Dollar Usage Limits ($ USD) per AI Agent API Connection</h3>
<p class="muted" style="margin:0 0 0.5rem">Set a hard USD spending cap on any AI connection (<code>$0</code> = unlimited). Calls fail closed once a connection reaches its dollar cap.</p>
<div id="agent-spend-limits-grid" class="spend-limit-grid"></div>
<h3>Token budget, usage telemetry &amp; benchmarks</h3>
<div id="agent-usage-benchmarks"></div>
</div>
<div data-api-pane="profiles" hidden>
<h3>Quick provider presets</h3>
<div id="agent-presets-bar" class="row" style="margin-bottom:0.65rem"></div>
<details class="desk-accordion" id="agent-profile-accordion">
<summary>Add or edit agent API profile (advanced)</summary>
<div class="desk-accordion-body">
<form id="agent-profile-form" class="compact">
<h3>Add / edit agent API profile</h3>
<div class="cfg-grid-2">
<div><label for="agent-profile-id">Profile ID</label><input id="agent-profile-id" placeholder="e.g. claude-architect or ollama-coder" required/></div>
<div><label for="agent-profile-label">Display label (optional)</label><input id="agent-profile-label" placeholder="e.g. Claude Sonnet 4 — Systems Architect"/></div>
<div><label for="agent-profile-provider">Provider protocol</label><select id="agent-profile-provider"></select></div>
<div><label for="agent-profile-model">Model ID</label><input id="agent-profile-model" placeholder="e.g. gemini-3.8-flash, claude-sonnet-4-6, gpt-4o" required/></div>
<div><label for="agent-profile-base-url">API Base URL (optional; HTTPS or loopback HTTP)</label><input id="agent-profile-base-url" placeholder="https://api.openai.com/v1 or http://127.0.0.1:11434/v1"/></div>
<div><label for="agent-profile-cred-ref">Credential env var name (never raw key)</label><input id="agent-profile-cred-ref" placeholder="e.g. OPENAI_API_KEY (blank for keyless local/mock)"/></div>
<div><label for="agent-profile-cents">Rate (USD cents / 1k tokens, optional)</label><input id="agent-profile-cents" type="number" min="0" placeholder="0 = use global setting"/></div>
<div><label for="agent-profile-max-tokens">Max output tokens (optional)</label><input id="agent-profile-max-tokens" type="number" min="1" max="131072" placeholder="512"/></div>
<div><label for="agent-profile-thinking">Thinking level</label><select id="agent-profile-thinking"><option value="off">off</option><option value="low">low</option><option value="medium">medium</option><option value="high">high</option><option value="max">max</option></select></div>
<div><label for="agent-profile-spend-limit">Dollar usage limit ($ USD, 0 = unlimited)</label><input id="agent-profile-spend-limit" type="number" min="0" step="0.01" placeholder="0.00"/></div>
<div><label for="agent-profile-token-budget">Token budget (0 = unlimited)</label><input id="agent-profile-token-budget" type="number" min="0" placeholder="0"/></div>
</div>
<label>Capabilities</label>
<div id="agent-profile-caps" class="cfg-check-row"></div>
<label>Allowed data classifications</label>
<div id="agent-profile-data" class="cfg-check-row"></div>
<div class="cfg-grid-2">
<div><label for="agent-profile-headers">Extra non-secret headers JSON (optional)</label><input id="agent-profile-headers" placeholder='{"X-Title":"FS-Corporation"}'/></div>
<div><label for="agent-profile-notes">Notes (optional)</label><input id="agent-profile-notes" placeholder="Role guidance or routing notes"/></div>
</div>
<div class="row" style="margin-top:0.5rem">
<label class="cfg-check-pill"><input id="agent-profile-enabled" type="checkbox" checked/> Enabled</label>
<button type="submit" class="chip active" id="agent-profile-save-btn" data-model-assign="1" disabled>Save agent API</button>
<button type="button" class="chip" id="agent-profile-clear-btn">Clear form</button>
<button type="button" class="chip" id="agent-seed-defaults-btn" data-model-assign="1" disabled>Seed starter profiles</button>
<span id="agent-profile-form-status" class="muted"></span>
</div>
</form>
</div>
</details>
<h3>Configured agent APIs</h3>
<div id="agent-profiles-list"></div>
</div>
<div data-api-pane="routing" hidden>
<h3>Assign any agent API to any role</h3>
<div class="row" style="margin-bottom:0.5rem">
<button type="button" class="chip active" data-role-filter="all">All roles</button>
<button type="button" class="chip" data-role-filter="company">Company default</button>
<button type="button" class="chip" data-role-filter="department">Departments</button>
<button type="button" class="chip" data-role-filter="position">Positions / roles</button>
<button type="button" class="chip" data-role-filter="employee">Hired staff</button>
<input id="role-routing-search" placeholder="Filter roles, departments, or profiles…" style="flex:1;min-width:12rem"/>
</div>
<div id="role-routing-matrix"></div>
<div class="desk-accordion-grid">
<details class="desk-accordion">
<summary>Pin custom role, employee, or task scope</summary>
<div class="desk-accordion-body">
<form id="custom-role-assign-form" class="compact">
<h3>Pin custom role, employee, or task scope</h3>
<div class="cfg-grid-2">
<div><label for="custom-assign-kind">Scope kind</label>
<select id="custom-assign-kind"><option value="position">position</option><option value="department">department</option><option value="employee">employee</option><option value="task">task</option><option value="company">company</option></select></div>
<div><label for="custom-assign-scope-id">Scope / Role ID</label><input id="custom-assign-scope-id" placeholder="e.g. engineering-developer or default" required/></div>
<div><label for="custom-assign-profile">Agent API profile</label><select id="custom-assign-profile" required></select></div>
</div>
<div class="row" style="margin-top:0.4rem">
<button type="submit" class="chip" data-model-assign="1" disabled>Assign to scope</button>
<span id="custom-assign-status" class="muted"></span>
</div>
</form>
</div>
</details>
<details class="desk-accordion">
<summary>Test effective role routing</summary>
<div class="desk-accordion-body">
<form id="routing-sim-form" class="compact">
<h3>Test effective role routing</h3>
<div class="cfg-grid-2">
<div><label for="routing-sim-dept">Department</label><select id="routing-sim-dept"></select></div>
<div><label for="routing-sim-pos">Position / Role</label><select id="routing-sim-pos"></select></div>
<div><label for="routing-sim-cap">Capability</label>
<select id="routing-sim-cap"><option value="text">text</option><option value="code_review">code_review</option><option value="code_generation">code_generation</option><option value="reasoning">reasoning</option><option value="tool_use">tool_use</option><option value="vision">vision</option><option value="planning">planning</option><option value="image_generation">image_generation</option></select></div>
<div><label for="routing-sim-class">Data classification</label>
<select id="routing-sim-class"><option value="public">public</option><option value="internal">internal</option><option value="restricted">restricted</option></select></div>
</div>
<div class="row" style="margin-top:0.4rem">
<button type="submit" class="chip">Resolve effective agent API</button>
<span id="routing-sim-result" class="muted"></span>
</div>
</form>
</div>
</details>
</div>
</div>
</section>
<section class="glass" id="settings" data-domain="more">
<h2>Settings &amp; configuration</h2>
<p class="muted">Runtime overlays persisted in SQLite (overlay → env → default), provider secret status (values never shown), market feeds, and read-only host config.</p>
<p id="settings-scope-notice" class="muted">Editing runtime settings requires the <code>company.pause</code> scope.</p>
<div class="row" role="tablist" aria-label="Settings tabs" style="margin-bottom:0.75rem">
<button type="button" class="chip active" data-settings-tab="runtime">Runtime &amp; limits</button>
<button type="button" class="chip" data-settings-tab="secrets">Secrets &amp; API keys</button>
<button type="button" class="chip" data-settings-tab="feeds">Market feeds</button>
<button type="button" class="chip" data-settings-tab="host">Host (read-only)</button>
</div>
<div data-settings-pane="runtime">
<form id="settings-runtime-form">
<div id="settings-runtime-fields"></div>
<div class="row" style="margin-top:0.65rem">
<button type="submit" class="chip active" id="settings-runtime-save-btn" data-settings-pause="1" disabled>Save runtime changes</button>
<button type="button" class="chip" id="settings-reset-all-btn" data-settings-pause="1" disabled>Reset all overlays</button>
<span id="settings-runtime-status" class="muted"></span>
</div>
</form>
</div>
<div data-settings-pane="secrets" hidden>
<p class="muted">Configuration status from <code>GET /api/v1/settings/secrets-status</code>. Secret values are never stored in SQLite or exposed to the browser. Set keys in your host environment or <code>.env</code> before starting the service.</p>
<div id="settings-secrets-list"></div>
</div>
<div data-settings-pane="feeds" hidden>
<p class="muted">Approved HTTPS market feeds only. Watchlist templates stay non-live.</p>
<div id="settings-feeds-list"></div>
<form id="settings-feed-approve-form" class="compact" style="margin-top:0.65rem">
<h3>Approve / re-approve HTTPS feed</h3>
<div class="cfg-grid-2">
<div><label for="settings-feed-id">Source ID</label><input id="settings-feed-id" placeholder="e.g. github-releases" required/></div>
<div><label for="settings-feed-url">HTTPS URL</label><input id="settings-feed-url" type="url" placeholder="https://example.com/feed.atom" required/></div>
</div>
<div class="row" style="margin-top:0.4rem">
<button type="submit" class="chip" data-feed-enroll="1" disabled>Approve feed</button>
<span id="settings-feed-status" class="muted"></span>
</div>
</form>
</div>
<div data-settings-pane="host" hidden>
<p class="muted">Host-bound network addresses are read-only in Settings and controlled by the host environment.</p>
<div id="settings-host-list"></div>
</div>
</section>
</main>
<footer class="rail sitemap-footer" id="sidebar" aria-label="CEO Desk Sitemap">
<div class="sitemap-inner">
<div class="sitemap-head">
<p class="brand">FS-Corporation</p>
<p class="muted desk-version" id="desk-version" aria-live="polite"></p>
</div>
<nav aria-label="Sitemap">
<div class="rail-group" role="group" aria-labelledby="rail-home">
<span id="rail-home" class="rail-group-label">Home</span>
<a href="#desk">CEO desk</a>
<a href="#decisions">Decisions</a>
<a href="#consultant">Consultant</a>
<a href="#hq">Headquarters</a>
<a href="#status">Status</a>
<a href="#governance">Governance</a>
</div>
<div class="rail-group" role="group" aria-labelledby="rail-work">
<span id="rail-work" class="rail-group-label">Work</span>
<a href="#scorecard">Scorecard</a>
<a href="#projects">Projects</a>
<a href="#cross-department">Cross-department</a>
<a href="#corporate-upgrades">Corporate upgrades</a>
<a href="#people">People &amp; staffing</a>
</div>
<div class="rail-group" role="group" aria-labelledby="rail-people">
<span id="rail-people" class="rail-group-label">People</span>
<a href="#recruiting-office">AI Recruiting Office</a>
<a href="#departments">Organization</a>
<a href="#head-inbox">Head inbox</a>
</div>
<div class="rail-group" role="group" aria-labelledby="rail-money">
<span id="rail-money" class="rail-group-label">Money</span>
<a href="#budget">Finance</a>
</div>
<div class="rail-group" role="group" aria-labelledby="rail-more">
<span id="rail-more" class="rail-group-label">More</span>
<a href="#intelligence">Intelligence</a>
<a href="#diagnostics">Diagnostics</a>
<a href="#activity">Activity</a>
<a href="#pairing">Phone pairing</a>
<a href="#agent-routing">Agent APIs &amp; roles</a>
<a href="#settings">Settings &amp; config</a>
<a href="#ota-updates-panel">Software Updates (OTA)</a>
</div>
</nav>
</div>
</footer>
</div>
<div id="fstech-auth-overlay" hidden class="fstech-auth-overlay">
<div class="glass" style="max-width:440px;width:100%;padding:1.65rem;border-color:rgba(56,189,248,0.4);box-shadow:0 24px 70px rgba(0,0,0,0.6)">
<h2 style="font-size:1.35rem;margin:0 0 0.4rem">Sign in to your company</h2>
<p class="muted" style="margin:0 0 1rem;font-size:0.88rem;line-height:1.5">Use the same sign-in as <strong>fs-tech.io</strong>.</p>
<form id="fstech-login-form">
<label for="fstech-login-id">Username or email</label>
<input id="fstech-login-id" type="text" autocomplete="username" placeholder="andrew or you@fs-tech.io" required/>
<label for="fstech-login-pw">Password</label>
<input id="fstech-login-pw" type="password" autocomplete="current-password" placeholder="Your fs-tech.io password" required/>
<p id="fstech-login-error" class="muted" style="color:#fda4af;min-height:1.1rem;margin:0.2rem 0 0.7rem;font-size:0.84rem"></p>
<div class="row" style="justify-content:space-between;align-items:center">
<button type="submit" class="chip active" id="fstech-login-submit" style="padding:0.55rem 1.15rem;font-weight:700">Sign in</button>
<a id="fstech-portal-link" href="https://fs-tech.io/admin" target="_blank" rel="noreferrer" class="muted" style="font-size:0.8rem">Who can do what</a>
</div>
</form>
</div>
</div>
<div id="project-wizard-modal" class="wiz-modal-backdrop" hidden role="dialog" aria-modal="true" aria-label="New Project and Proposal Wizard">
<div class="wiz-modal glass">
<div class="wiz-modal-head">
<div>
<h2>Project &amp; Delegation Wizard</h2>
<p class="muted" style="margin:0;font-size:0.82rem">Enroll project, verify governance &amp; dependencies, budget teams, and delegate ordered tasks in one flow.</p>
</div>
<button type="button" class="chip" id="wiz-close-btn">Close ×</button>
</div>
<div class="wiz-stepper" id="wiz-stepper" role="tablist" aria-label="Project wizard steps">
<button type="button" class="chip active" data-wiz-step="1">1. Basics &amp; Repo</button>
<button type="button" class="chip" data-wiz-step="2">2. Dependencies</button>
<button type="button" class="chip" data-wiz-step="3">3. Team Budgets</button>
<button type="button" class="chip" data-wiz-step="4">4. Tasks &amp; Handoffs</button>
<button type="button" class="chip" data-wiz-step="5">5. Review &amp; Launch</button>
</div>
<div class="wiz-modal-grid">
<div id="wiz-step-body" class="wiz-main-col"></div>
<aside id="wiz-preflight-rail" class="wiz-rail-col"></aside>
</div>
<div class="wiz-modal-foot">
<button type="button" class="chip" id="wiz-back-btn" hidden>← Back</button>
<div class="row" style="margin:0;margin-left:auto">
<button type="button" class="chip active" id="wiz-next-btn">Next Step →</button>
<button type="button" class="chip chip-success" id="wiz-launch-btn" hidden disabled>Create, Budget &amp; Delegate Project</button>
</div>
</div>
</div>
</div>
<div id="repo-browser-modal" class="wiz-modal-backdrop" hidden role="dialog" aria-modal="true" aria-label="Browse Local Drive and GitHub Repositories">
<div class="wiz-modal glass rb-modal">
<div class="wiz-modal-head">
<div>
<h2>Browse Local Drive &amp; GitHub Repositories</h2>
<p class="muted" style="margin:0;font-size:0.82rem">Attach any local project folder or private/public GitHub repository (via GITHUB_TOKEN in API Manager) — no GitHub App required.</p>
</div>
<button type="button" class="chip" id="rb-close-btn">Close ×</button>
</div>
<div class="row" style="gap:0.45rem">
<button type="button" class="chip active" data-rb-tab="local">📁 Local Drive Folders</button>
<button type="button" class="chip" data-rb-tab="github">🔒 GitHub Repos (Private &amp; Public via PAT)</button>
<span id="rb-status" class="muted" style="font-size:0.8rem;margin-left:auto"></span>
</div>
<div class="rb-body-grid">
<div class="rb-browser-col">
<div id="rb-pane-local"></div>
<div id="rb-pane-github" hidden></div>
</div>
<aside class="rb-inspector-col" id="rb-inspector"></aside>
</div>
</div>
</div>
<script src="/static/hq/sprites.js"></script>
<script src="/static/hq/furniture.js"></script>
<script src="/static/hq/campus.js"></script>
<script src="/static/hq/hq-audio.js"></script>
<script src="/static/hq/world-3d.js"></script>
<script src="/static/hq/world-engine.js"></script>
<script src="/static/hq/settings-ui.js"></script>
<script src="/static/hq/recruiting-ui.js"></script>
<script src="/static/hq/desk-features.js"></script>
<script src="/static/hq/repository-work.js"></script>
<script src="/static/hq/guided-desk.js"></script>
<script src="/static/hq/repo-browser.js"></script>
<script src="/static/hq/boardroom.js"></script>
<script src="/static/hq/field-help.js"></script>
<script src="/static/hq/metrics-ui.js"></script>
<script src="/static/hq/project-wizard.js"></script>
<script src="/static/hq/ota-ui.js"></script>
<script src="/static/hq/org-architect.js"></script>
<script>
let headers = (function () {
  const t = (localStorage.getItem('ownerToken') || '').trim();
  return t ? {Authorization: 'Bearer ' + t} : {};
})();
let fsTechAuthMode = { fstech_auth_enabled: false, authenticated: false };
function refreshOwnerTokenStatus() {
  const status = document.getElementById('owner-token-status');
  const row = document.getElementById('owner-token-row');
  if (fsTechAuthMode.auth_provider === 'local-desktop' || fsTechAuthMode.desktop_mode) {
    if (row) row.hidden = true;
    if (status) status.textContent = 'Local Desktop App · Owner Access (automatic on 127.0.0.1 — no sign-in or owner token needed).';
    return;
  }
  if (fsTechAuthMode.fstech_auth_enabled || window.__FSTECH_CORP_DEMO__) {
    if (row) row.hidden = true;
    if (status) status.textContent = 'Authenticated via fs-tech.io permissions — no owner key needed.';
    return;
  }
  if (row) row.hidden = false;
  const has = !!(localStorage.getItem('ownerToken')||'').trim();
  if (status) status.textContent = has ? 'Owner token present in this browser.' : 'No owner token yet — paste from the secure copy, then Save.';
  const inp = document.getElementById('owner-token-input');
  if (inp) inp.value = '';
}
function applyAuthModeUi(mode) {
  fsTechAuthMode = mode || { fstech_auth_enabled: false, authenticated: false };
  const overlay = document.getElementById('fstech-auth-overlay');
  const pill = document.getElementById('ceo-auth-pill');
  const signOutBtn = document.getElementById('ceo-signout-btn');
  const portalLink = document.getElementById('fstech-portal-link');
  if (portalLink && fsTechAuthMode.fstech_public_url) {
    portalLink.href = fsTechAuthMode.fstech_public_url + '/admin';
  }
  const authed = Boolean(fsTechAuthMode.authenticated || window.__FSTECH_CORP_DEMO__);
  if (authed) {
    window.__FS_CORP_AUTH_READY__ = true;
    if (fsTechAuthMode.auth_provider === 'local-desktop') {
      // Drop any stale pasted token from a previous install so the HttpOnly desktop session cookie governs cleanly
      try { localStorage.removeItem('ownerToken'); } catch (e) {}
      headers = {};
    }
    if (overlay) overlay.hidden = true;
  } else if (fsTechAuthMode.fstech_auth_enabled) {
    window.__FS_CORP_AUTH_READY__ = false;
    if (overlay) overlay.hidden = false;
  } else {
    if (overlay) overlay.hidden = true;
  }
  if (pill && fsTechAuthMode.user && fsTechAuthMode.auth_provider === 'fs-tech.io') {
    const roleLabel = fsTechAuthMode.access_level === 'read_only' ? 'Read-Only' : 'Admin';
    pill.textContent = 'FS-Tech.io · @' + (fsTechAuthMode.user.username || 'user') + ' · ' + roleLabel;
    pill.hidden = false;
    if (signOutBtn && !window.__FSTECH_CORP_DEMO__) signOutBtn.hidden = false;
  } else if (pill && fsTechAuthMode.auth_provider === 'local-desktop') {
    pill.textContent = 'Local Desktop · Owner';
    pill.hidden = false;
    if (signOutBtn) signOutBtn.hidden = true;
  } else if (pill) {
    pill.hidden = true;
    if (signOutBtn) signOutBtn.hidden = true;
  }
  refreshOwnerTokenStatus();
}
document.getElementById('owner-token-save').addEventListener('click', () => {
  const value = document.getElementById('owner-token-input').value.trim();
  if (!value) { alert('Paste the owner token first'); return; }
  localStorage.setItem('ownerToken', value);
  if (repoWork.loaded()) { location.reload(); return; }
  headers = {Authorization: 'Bearer ' + value};
  window.__FS_CORP_AUTH_READY__ = true;
  refreshOwnerTokenStatus();
  loadRemoteAccess();
  load();
  if (worldEngine && worldEngine.connectEventStream) worldEngine.connectEventStream();
});
document.getElementById('fstech-login-form').addEventListener('submit', async (ev) => {
  ev.preventDefault();
  const idEl = document.getElementById('fstech-login-id');
  const pwEl = document.getElementById('fstech-login-pw');
  const errEl = document.getElementById('fstech-login-error');
  const btn = document.getElementById('fstech-login-submit');
  errEl.textContent = '';
  btn.disabled = true;
  btn.textContent = 'Signing in…';
  try {
    const res = await fetch('/api/v1/auth/fstech-login', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      credentials: 'same-origin',
      body: JSON.stringify({identifier: idEl.value.trim(), password: pwEl.value}),
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) {
      errEl.textContent = body.detail || body.error || ('Sign-in failed (' + res.status + ')');
      return;
    }
    pwEl.value = '';
    // Drop any stale pasted token so fs-tech.io HttpOnly cookie governs permissions cleanly
    localStorage.removeItem('ownerToken');
    headers = {};
    applyAuthModeUi({
      fstech_auth_enabled: true,
      fstech_public_url: fsTechAuthMode.fstech_public_url,
      authenticated: true,
      auth_provider: 'fs-tech.io',
      access_level: body.access_level,
      user: body.user,
    });
    loadRemoteAccess();
    await load();
    if (worldEngine && worldEngine.connectEventStream) worldEngine.connectEventStream();
  } catch (err) {
    errEl.textContent = String(err.message || err);
  } finally {
    btn.disabled = false;
    btn.textContent = 'Sign in';
  }
});
document.getElementById('ceo-signout-btn').addEventListener('click', async () => {
  try {
    await fetch('/api/v1/auth/fstech-logout', {method: 'POST', credentials: 'same-origin'});
  } catch (e) {}
  localStorage.removeItem('ownerToken');
  if (repoWork.loaded()) { location.reload(); return; }
  headers = {};
  window.__FS_CORP_AUTH_READY__ = false;
  applyAuthModeUi({
    fstech_auth_enabled: fsTechAuthMode.fstech_auth_enabled,
    fstech_public_url: fsTechAuthMode.fstech_public_url,
    authenticated: false,
  });
});
refreshOwnerTokenStatus();
function fill(id, items, text) {
  const el = document.getElementById(id);
  el.innerHTML = '';
  items.forEach(item => {
    const li = document.createElement('li');
    li.textContent = text(item);
    el.appendChild(li);
  });
}
function formatMeasurementDeltas(deltas) {
  if (!deltas) return '';
  return Object.keys(deltas).map(k => {
    const v = deltas[k];
    const sign = v > 0 ? '+' : '';
    return k + ': ' + sign + v;
  }).join(', ');
}
function renderConsultantMeasures(items) {
  const list = document.getElementById('consultant-measures-list');
  if (!list) return;
  list.innerHTML = '';
  (items || []).forEach(item => {
    const li = document.createElement('li');
    const title = item.proposal_id || item.work_order_id || 'work order';
    const baseline = item.baseline ? 'baseline captured' : 'no baseline';
    const after = item.after ? 'after captured' : 'awaiting after';
    const span = document.createElement('span');
    span.textContent = title + ' — ' + item.status + ' — ' + baseline + ' · ' + after;
    li.appendChild(span);
    const deltasText = formatMeasurementDeltas(item.deltas);
    if (deltasText) {
      const muted = document.createElement('span');
      muted.className = 'muted';
      muted.textContent = ' · deltas: ' + deltasText;
      li.appendChild(muted);
    }
    if (item.baseline && !item.after) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'chip';
      btn.textContent = 'Complete outcome';
      btn.style.marginLeft = '0.5rem';
      btn.disabled = !deskPauseEnabled;
      btn.addEventListener('click', async () => {
        if (!deskPauseEnabled) {
          alert('Complete outcome requires CEO company.pause scope.');
          return;
        }
        try {
          await postFinanceCommand(
            '/api/v1/work-orders/' + encodeURIComponent(String(item.work_order_id)) + '/complete-outcome',
            {outcome: {status: 'done'}},
            'desk-measure-complete-' + item.work_order_id + '-' + Date.now(),
          );
          load();
        } catch (e) {
          alert(e instanceof Error ? e.message : String(e));
        }
      });
      li.appendChild(btn);
    }
    list.appendChild(li);
  });
}
function listed(items, fn) {
  const arr = items || [];
  return arr.length ? arr.map(fn).join(', ') : 'none';
}
function pad(n) { return String(n).padStart(2, '0'); }
function formatFinanceUsd(cents) {
  const n = Number(cents);
  if (!Number.isFinite(n)) return '$—';
  return new Intl.NumberFormat('en-US', {style: 'currency', currency: 'USD'}).format(n / 100);
}
function toFinanceLocalValue(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const p = n => String(n).padStart(2, '0');
  return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate())
    + 'T' + p(d.getHours()) + ':' + p(d.getMinutes());
}
function fromFinanceLocalValue(local) {
  const d = new Date(local);
  if (Number.isNaN(d.getTime())) throw new Error('Invalid datetime');
  return d.toISOString();
}
let financeBilledCosts = [];
let financeProviderInvoices = [];
let financeExpandedInvoiceId = '';
let financeExpandedProviderInvoiceId = '';
let deskPauseEnabled = false;
function setFinanceMutateEnabled(enabled) {
  deskPauseEnabled = !!enabled;
  const notice = document.getElementById('finance-scope-notice');
  notice.hidden = !!enabled;
  [
    'desk-finance-invoice-submit',
    'desk-finance-adjustment-submit',
    'desk-finance-period-submit',
    'desk-finance-invoice-month',
    'desk-finance-period-30d',
    'desk-finance-provider-invoice-submit',
    'desk-finance-provider-allocate-submit',
    'desk-finance-provider-csv-submit',
  ].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.disabled = !enabled;
  });
  document.querySelectorAll('[data-finance-close], [data-finance-open-next], [data-finance-provider-void]').forEach(btn => {
    btn.disabled = !enabled;
  });
}
setFinanceMutateEnabled(false);
let orgWriteEnabled = false;
let canReadDevelopment = false;
let modelAssignEnabled = false;
let worldEngine = null;
let settingsUi = null;
let deskFeatures = null;
let recruitingUi = null;
const repoWork = window.createRepositoryWork(() => headers, async () => {
  const [projects, org, inbox] = await Promise.all(['projects', 'org', 'inbox/head'].map(async path => {
    const res = await fetch('/api/v1/' + path, {headers});
    if (!res.ok) throw Error('Refresh the Desk to update project lists.');
    return res.json();
  }));
  repoWork.populate(projects.projects || [], org.departments || []);
  if (deskFeatures) deskFeatures.renderProjects(projects.projects || []);
  renderHeadInbox(inbox.items || []);
});
const guidedDesk = window.createGuidedDesk(() => headers);
window.__repoBrowser = window.createRepoBrowser ? window.createRepoBrowser({ getHeaders: () => headers }) : null;
const boardroom = window.createBoardroom(() => headers, () => worldEngine, loadActivity, () => load());
function setOrgMutateEnabled(enabled) {
  orgWriteEnabled = !!enabled;
  boardroom.setWrite(orgWriteEnabled);
  document.querySelectorAll('[data-org-write-notice]').forEach(notice => {
    notice.hidden = !!enabled;
  });
  [
    'desk-org-create-dept-submit',
    'desk-org-appoint-head-submit',
    'desk-org-vacate-head-submit',
    'desk-org-assign-position-submit',
    'desk-org-release-assignment-submit',
    'desk-org-create-position-submit',
    'desk-org-reorder-submit',
    'desk-org-create-objective-submit',
    'desk-org-create-cross-dept-submit',
    'desk-org-propose-division-submit',
    'staffing-scan-btn',
    'default-floorplan-btn',
  ].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.disabled = !enabled;
  });
  document.querySelectorAll('[data-org-write]').forEach(btn => {
    btn.disabled = !enabled;
  });
  if (worldEngine && worldEngine.setOrgWriteEnabled) {
    worldEngine.setOrgWriteEnabled(orgWriteEnabled);
  }
  if (recruitingUi && recruitingUi.setCanWrite) {
    recruitingUi.setCanWrite(orgWriteEnabled);
  }
}
setOrgMutateEnabled(false);
function renderFinanceOverview(summary) {
  const el = document.getElementById('finance-overview');
  if (!summary) {
    el.textContent = 'No finance summary loaded.';
    return;
  }
  const open = summary.open_budget_period;
  el.innerHTML = '';
  const grid = document.createElement('div');
  grid.className = 'desk-kpi-grid';
  const cards = [
    {label: 'Gross billed', value: formatFinanceUsd(summary.billed_cost_gross_cents)},
    {label: 'Adjustments', value: formatFinanceUsd(summary.billed_adjustment_cents)},
    {label: 'Net billed', value: formatFinanceUsd(summary.billed_cost_cents)},
    {label: 'Revenue', value: formatFinanceUsd(summary.revenue_cents)},
  ];
  if (summary.provider_invoice_variance_cents != null) {
    cards.push({label: 'Provider invoice variance', value: formatFinanceUsd(summary.provider_invoice_variance_cents)});
  }
  cards.forEach(c => {
    const box = document.createElement('div');
    box.className = 'desk-kpi';
    const lbl = document.createElement('div');
    lbl.className = 'desk-kpi-label';
    lbl.textContent = c.label;
    const val = document.createElement('div');
    val.className = 'desk-kpi-value';
    val.textContent = c.value;
    box.appendChild(lbl);
    box.appendChild(val);
    grid.appendChild(box);
  });
  el.appendChild(grid);
  const openLine = document.createElement('p');
  openLine.className = 'muted';
  if (open) {
    openLine.textContent = 'Open period: ' + open.period_start + ' → ' + open.period_end
      + ' · limit ' + formatFinanceUsd(open.limit_cents);
  } else {
    openLine.textContent = 'No open budget period.';
  }
  el.appendChild(openLine);
  if (summary.pricing && summary.pricing.model_cents_per_1k_configured === false) {
    const hint = document.createElement('p');
    hint.className = 'muted';
    hint.id = 'finance-pricing-hint';
    hint.textContent = summary.pricing.hint
      || 'Billed lines may stay $0 until FS_CORP_MODEL_CENTS_PER_1K_TOKENS or a profile rate is set.';
    el.appendChild(hint);
  }
}
async function toggleFinanceInvoice(invoiceId) {
  const list = document.getElementById('finance-invoice-list');
  const existing = list.querySelector('[data-invoice-detail="' + invoiceId + '"]');
  if (financeExpandedInvoiceId === invoiceId) {
    financeExpandedInvoiceId = '';
    if (existing) existing.remove();
    return;
  }
  financeExpandedInvoiceId = invoiceId;
  list.querySelectorAll('[data-invoice-detail]').forEach(node => node.remove());
  const detail = document.createElement('li');
  detail.dataset.invoiceDetail = invoiceId;
  detail.className = 'muted';
  detail.textContent = 'Loading lines…';
  const parentBtn = list.querySelector('[data-invoice-id="' + invoiceId + '"]');
  if (parentBtn && parentBtn.parentElement) {
    parentBtn.parentElement.insertAdjacentElement('afterend', detail);
  } else {
    list.appendChild(detail);
  }
  try {
    const res = await fetch('/api/v1/finance/invoices/' + encodeURIComponent(invoiceId), {headers});
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(typeof body === 'string' ? body : (body.detail || res.statusText));
    const lines = ((body.body || {}).lines) || body.lines || [];
    detail.textContent = '';
    if (!lines.length) {
      detail.textContent = 'No line items.';
      return;
    }
    lines.forEach(line => {
      const row = document.createElement('div');
      row.textContent = (line.provider || '') + ' · ' + formatFinanceUsd(line.amount_cents)
        + ' · ' + (line.billed_cost_id || '');
      detail.appendChild(row);
    });
  } catch (error) {
    detail.textContent = error instanceof Error ? error.message : String(error);
  }
}
function renderFinanceInvoices(invoices) {
  const list = document.getElementById('finance-invoice-list');
  list.innerHTML = '';
  if (!(invoices || []).length) {
    const li = document.createElement('li');
    li.className = 'muted';
    li.textContent = 'No invoices yet.';
    list.appendChild(li);
    return;
  }
  invoices.forEach(invoice => {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'chip';
    btn.dataset.invoiceId = invoice.id;
    btn.textContent = String(invoice.id).slice(0, 8) + '… · ' + formatFinanceUsd(invoice.total_cents);
    btn.addEventListener('click', () => { void toggleFinanceInvoice(String(invoice.id)); });
    const meta = document.createElement('div');
    meta.className = 'muted';
    meta.textContent = (invoice.period_start || '') + ' → ' + (invoice.period_end || '')
      + ' · ' + (invoice.line_count || 0) + ' lines';
    li.appendChild(btn);
    li.appendChild(meta);
    list.appendChild(li);
  });
}
async function toggleFinanceProviderInvoice(invoiceId) {
  const list = document.getElementById('finance-provider-invoice-list');
  const existing = list.querySelector('[data-provider-invoice-detail="' + invoiceId + '"]');
  if (financeExpandedProviderInvoiceId === invoiceId) {
    financeExpandedProviderInvoiceId = '';
    if (existing) existing.remove();
    return;
  }
  financeExpandedProviderInvoiceId = invoiceId;
  list.querySelectorAll('[data-provider-invoice-detail]').forEach(node => node.remove());
  const detail = document.createElement('li');
  detail.dataset.providerInvoiceDetail = invoiceId;
  detail.className = 'muted';
  detail.textContent = 'Loading allocations…';
  const parentBtn = list.querySelector('[data-provider-invoice-id="' + invoiceId + '"]');
  if (parentBtn && parentBtn.parentElement) {
    parentBtn.parentElement.insertAdjacentElement('afterend', detail);
  } else {
    list.appendChild(detail);
  }
  try {
    const res = await fetch('/api/v1/finance/provider-invoices/' + encodeURIComponent(invoiceId), {headers});
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(typeof body === 'string' ? body : (body.detail || res.statusText));
    detail.textContent = '';
    const allocations = body.allocations || [];
    if (!allocations.length) {
      detail.textContent = 'No allocations yet.';
      return;
    }
    allocations.forEach(line => {
      const row = document.createElement('div');
      row.textContent = (line.billed_cost_id || '') + ' · est ' + formatFinanceUsd(line.estimated_cents)
        + ' · alloc ' + formatFinanceUsd(line.allocated_cents)
        + ' · variance ' + formatFinanceUsd(line.variance_cents);
      detail.appendChild(row);
    });
  } catch (error) {
    detail.textContent = error instanceof Error ? error.message : String(error);
  }
}
function renderFinanceProviderInvoices(invoices) {
  financeProviderInvoices = invoices || [];
  const list = document.getElementById('finance-provider-invoice-list');
  list.innerHTML = '';
  if (!financeProviderInvoices.length) {
    const li = document.createElement('li');
    li.className = 'muted';
    li.textContent = 'No provider invoices yet.';
    list.appendChild(li);
    fillProviderInvoiceSelect([]);
    fillProviderBilledCostSelect([]);
    return;
  }
  financeProviderInvoices.forEach(invoice => {
    const li = document.createElement('li');
    const row = document.createElement('div');
    row.className = 'row';
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'chip';
    btn.dataset.providerInvoiceId = invoice.id;
    btn.textContent = (invoice.provider || '') + ' · ' + (invoice.external_id || '')
      + ' · ' + formatFinanceUsd(invoice.total_cents);
    btn.addEventListener('click', () => { void toggleFinanceProviderInvoice(String(invoice.id)); });
    row.appendChild(btn);
    if (invoice.status === 'open') {
      const voidBtn = document.createElement('button');
      voidBtn.type = 'button';
      voidBtn.className = 'chip';
      voidBtn.dataset.financeProviderVoid = String(invoice.id);
      voidBtn.textContent = 'Void';
      voidBtn.disabled = !deskPauseEnabled;
      voidBtn.addEventListener('click', () => { void voidFinanceProviderInvoice(invoice); });
      row.appendChild(voidBtn);
    }
    li.appendChild(row);
    const meta = document.createElement('div');
    meta.className = 'muted';
    meta.textContent = (invoice.status || '') + ' · allocated ' + formatFinanceUsd(invoice.allocated_cents)
      + ' · unallocated ' + formatFinanceUsd(invoice.unallocated_cents)
      + ' · variance ' + formatFinanceUsd(invoice.variance_cents);
    li.appendChild(meta);
    list.appendChild(li);
  });
  fillProviderInvoiceSelect(financeProviderInvoices);
  fillProviderBilledCostSelect(financeBilledCosts);
  setFinanceMutateEnabled(document.getElementById('finance-scope-notice').hidden);
}
function fillProviderInvoiceSelect(invoices) {
  const select = document.getElementById('desk-finance-provider-invoice-select');
  const prev = select.value;
  select.innerHTML = '';
  const open = (invoices || []).filter(item => item.status === 'open');
  if (!open.length) {
    const opt = document.createElement('option');
    opt.value = '';
    opt.textContent = 'No open provider invoices';
    select.appendChild(opt);
    return;
  }
  open.forEach(item => {
    const opt = document.createElement('option');
    opt.value = item.id;
    opt.textContent = (item.provider || '') + ' · ' + (item.external_id || '')
      + ' · unallocated ' + formatFinanceUsd(item.unallocated_cents);
    select.appendChild(opt);
  });
  if (open.some(item => item.id === prev)) select.value = prev;
}
function fillProviderBilledCostSelect(costs) {
  const select = document.getElementById('desk-finance-provider-billed-cost');
  const prev = select.value;
  select.innerHTML = '';
  if (!(costs || []).length) {
    const opt = document.createElement('option');
    opt.value = '';
    opt.textContent = 'No billed costs';
    select.appendChild(opt);
    return;
  }
  costs.forEach(item => {
    const opt = document.createElement('option');
    opt.value = item.id;
    opt.textContent = (item.provider || '') + ' · ' + formatFinanceUsd(item.amount_cents)
      + ' · ' + (item.id || '');
    select.appendChild(opt);
  });
  if (costs.some(item => item.id === prev)) select.value = prev;
}
async function voidFinanceProviderInvoice(invoice) {
  if (!deskPauseEnabled) {
    alert('Void requires CEO company.pause scope.');
    return;
  }
  if (!window.confirm('Void provider invoice ' + (invoice.external_id || invoice.id) + '?')) return;
  try {
    await postFinanceCommand(
      '/api/v1/finance/provider-invoices/' + encodeURIComponent(String(invoice.id)) + '/void',
      {},
      'desk-finance-provider-void-' + invoice.id + '-' + Date.now(),
    );
    document.getElementById('finance-provider-invoice-status').textContent = ' Provider invoice voided.';
    await loadFinance();
  } catch (error) {
    document.getElementById('finance-provider-invoice-status').textContent =
      ' ' + (error instanceof Error ? error.message : String(error));
  }
}
function renderFinanceAdjustments(adjustments) {
  const list = document.getElementById('finance-adjustment-list');
  list.innerHTML = '';
  if (!(adjustments || []).length) {
    const li = document.createElement('li');
    li.className = 'muted';
    li.textContent = 'No adjustments yet.';
    list.appendChild(li);
    return;
  }
  adjustments.forEach(item => {
    const li = document.createElement('li');
    li.innerHTML = '<strong></strong><div class="muted"></div>';
    li.querySelector('strong').textContent = item.kind || '';
    li.querySelector('div').textContent = (item.billed_cost_id || '') + ' · '
      + formatFinanceUsd(item.amount_cents) + ' · ' + (item.reason || '');
    list.appendChild(li);
  });
}
function renderFinancePeriods(periods) {
  const list = document.getElementById('finance-period-list');
  list.innerHTML = '';
  if (!(periods || []).length) {
    const li = document.createElement('li');
    li.className = 'muted';
    li.textContent = 'No budget periods.';
    list.appendChild(li);
    return;
  }
  periods.forEach(period => {
    const li = document.createElement('li');
    const meta = document.createElement('div');
    const closed = !!period.closed;
    meta.textContent = (period.period_start || '') + ' → ' + (period.period_end || '')
      + ' · limit ' + formatFinanceUsd(period.limit_cents)
      + (closed ? ' · closed' : ' · open');
    li.appendChild(meta);
    if (!closed) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'chip';
      btn.dataset.financeClose = String(period.id);
      btn.textContent = 'Close period';
      btn.addEventListener('click', () => { void closeFinancePeriod(period); });
      li.appendChild(btn);
    } else {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'chip';
      btn.dataset.financeOpenNext = String(period.id);
      btn.textContent = 'Open next period';
      btn.addEventListener('click', () => { void openFinanceNextPeriod(period); });
      li.appendChild(btn);
    }
    list.appendChild(li);
  });
  setFinanceMutateEnabled(document.getElementById('finance-scope-notice').hidden);
}
function fillFinanceBilledCosts(costs) {
  financeBilledCosts = costs || [];
  const select = document.getElementById('desk-finance-billed-cost');
  const prev = select.value;
  select.innerHTML = '';
  if (!financeBilledCosts.length) {
    const opt = document.createElement('option');
    opt.value = '';
    opt.textContent = 'No creditable lines';
    select.appendChild(opt);
    return;
  }
  financeBilledCosts.forEach(item => {
    const opt = document.createElement('option');
    opt.value = item.id;
    opt.textContent = (item.provider || '') + ' · ' + formatFinanceUsd(item.amount_cents)
      + ' · remaining ' + formatFinanceUsd(item.remaining_creditable_cents);
    select.appendChild(opt);
  });
  if (financeBilledCosts.some(item => item.id === prev)) select.value = prev;
  fillProviderBilledCostSelect(financeBilledCosts);
}
async function applyFinancePauseFromSession() {
  canReadDevelopment = false;
  try {
    const res = await fetch('/api/v1/session', {headers});
    if (!res.ok) {
      setFinanceMutateEnabled(false);
      setOrgMutateEnabled(false);
      setDispatchEnrollEnabled(false);
      modelAssignEnabled = false;
      if (settingsUi) settingsUi.setScopes({pause: false, modelAssign: false, enroll: false});
      if (deskFeatures) deskFeatures.setSessionScopes([]);
      return;
    }
    const body = await res.json();
    const scopes = Array.isArray(body.scopes) ? body.scopes : [];
    const hasWildcard = scopes.indexOf('*') !== -1;
    canReadDevelopment = !!body.can_read_development;
    setFinanceMutateEnabled(scopes.indexOf('company.pause') !== -1 || hasWildcard);
    setOrgMutateEnabled(scopes.indexOf('organization.write') !== -1 || hasWildcard);
    setDispatchEnrollEnabled(scopes.indexOf('project.enroll') !== -1 || hasWildcard);
    modelAssignEnabled = (scopes.indexOf('model.assign') !== -1 || hasWildcard);
    if (settingsUi) {
      settingsUi.setScopes({
        pause: deskPauseEnabled,
        modelAssign: modelAssignEnabled,
        enroll: dispatchEnrollEnabled,
      });
    }
    if (deskFeatures) deskFeatures.setSessionScopes(scopes);
  } catch (e) {
    setFinanceMutateEnabled(false);
    setOrgMutateEnabled(false);
    setDispatchEnrollEnabled(false);
    modelAssignEnabled = false;
    if (settingsUi) settingsUi.setScopes({pause: false, modelAssign: false, enroll: false});
    if (deskFeatures) deskFeatures.setSessionScopes([]);
  }
}
async function loadFinance() {
  financeExpandedInvoiceId = '';
  financeExpandedProviderInvoiceId = '';
  const err = document.getElementById('finance-load-error');
  err.hidden = true;
  err.textContent = '';
  try {
    const [summaryRes, invRes, provInvRes, adjRes, perRes, costRes] = await Promise.all([
      fetch('/api/v1/finance/summary', {headers}),
      fetch('/api/v1/finance/invoices', {headers}),
      fetch('/api/v1/finance/provider-invoices', {headers}),
      fetch('/api/v1/finance/adjustments', {headers}),
      fetch('/api/v1/finance/budget-periods', {headers}),
      fetch('/api/v1/finance/billed-costs', {headers}),
    ]);
    const summary = await summaryRes.json().catch(() => null);
    const invoices = await invRes.json().catch(() => ({}));
    const providerInvoices = await provInvRes.json().catch(() => ({}));
    const adjustments = await adjRes.json().catch(() => ({}));
    const periods = await perRes.json().catch(() => ({}));
    const costs = await costRes.json().catch(() => ({}));
    if (![summaryRes, invRes, provInvRes, adjRes, perRes, costRes].every(r => r.ok)) {
      throw new Error('Finance data could not be loaded.');
    }
    renderFinanceOverview(summary);
    renderFinanceInvoices(invoices.invoices || []);
    renderFinanceProviderInvoices(providerInvoices.provider_invoices || []);
    renderFinanceAdjustments(adjustments.adjustments || []);
    renderFinancePeriods(periods.periods || []);
    fillFinanceBilledCosts(costs.billed_costs || []);
  } catch (error) {
    renderFinanceOverview(null);
    renderFinanceInvoices([]);
    renderFinanceProviderInvoices([]);
    renderFinanceAdjustments([]);
    renderFinancePeriods([]);
    fillFinanceBilledCosts([]);
    err.hidden = false;
    err.textContent = 'Finance data could not be loaded: '
      + (error instanceof Error ? error.message : String(error));
  }
}
async function postFinanceCommand(path, payload, idempotencyKey) {
  const res = await fetch(path, {
    method: 'POST',
    headers: {
      ...headers,
      'Content-Type': 'application/json',
      'Idempotency-Key': idempotencyKey,
    },
    body: JSON.stringify({payload}),
  });
  const text = await res.text();
  let body = text;
  try { body = text ? JSON.parse(text) : {}; } catch (e) { body = text; }
  if (res.status === 403) {
    setFinanceMutateEnabled(false);
  }
  if (!res.ok) {
    const detail = (body && body.detail) ? body.detail : text;
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
  }
  return body;
}
async function closeFinancePeriod(period) {
  if (!window.confirm('Close this budget period? Snapshot will be frozen.')) return;
  try {
    await postFinanceCommand(
      '/api/v1/finance/budget-periods/' + encodeURIComponent(String(period.id)) + '/close',
      {},
      'desk-finance-close-' + period.id + '-' + Date.now(),
    );
    document.getElementById('desk-finance-period-start').value =
      toFinanceLocalValue(String(period.period_end));
    document.getElementById('finance-period-status').textContent = ' Period closed.';
    await loadFinance();
  } catch (error) {
    document.getElementById('finance-period-status').textContent =
      ' ' + (error instanceof Error ? error.message : String(error));
  }
}
async function openFinanceNextPeriod(period) {
  try {
    await postFinanceCommand(
      '/api/v1/finance/budget-periods/' + encodeURIComponent(String(period.id)) + '/open-next',
      {},
      'desk-finance-open-next-' + period.id + '-' + Date.now(),
    );
    document.getElementById('finance-period-status').textContent = ' Next period opened.';
    await loadFinance();
  } catch (error) {
    document.getElementById('finance-period-status').textContent =
      ' ' + (error instanceof Error ? error.message : String(error));
  }
}
let headquartersRooms = [];
function renderActivityBadges(items) {
  if (worldEngine && worldEngine.setActivity) {
    worldEngine.setActivity(items || []);
    return;
  }
  document.querySelectorAll('.activity-badge').forEach(node => node.remove());
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const byRoom = new Map();
  (items || []).forEach(item => {
    const fallback = headquartersRooms.find(
      room => room.department_id && room.department_id === item.department_id);
    const roomId = item.room_id || (fallback && fallback.id);
    if (!roomId) return;
    if (!byRoom.has(roomId)) byRoom.set(roomId, []);
    byRoom.get(roomId).push(item);
  });
  byRoom.forEach((sessions, roomId) => {
    const target = Array.from(document.querySelectorAll('#floor [data-room-id]')).find(
      node => node.getAttribute('data-room-id') === roomId);
    if (!target || typeof target.getBBox !== 'function') return;
    const box = target.getBBox();
    const badge = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    badge.setAttribute('cx', box.x + box.width - 4);
    badge.setAttribute('cy', box.y + 4);
    badge.setAttribute('r', Math.min(3.5, 2 + sessions.length * 0.4));
    badge.setAttribute('class', 'activity-badge' + (reduced ? '' : ' activity-pulse'));
    badge.setAttribute(
      'aria-label', sessions.length + ' active session' + (sessions.length === 1 ? '' : 's'));
    document.getElementById('floor').appendChild(badge);
  });
}
async function loadActivity() {
  if (!window.__FS_CORP_AUTH_READY__ && !(headers && headers.Authorization && headers.Authorization !== 'Bearer ')) return;
  const response = await fetch('/api/v1/activity', {headers, credentials: 'same-origin'});
  if (!response.ok) return;
  const body = await response.json();
  const items = body.items || [];
  fill(
    'activity-list', items,
    item => item.kind + ' — ' + (item.department_id || 'unassigned') + ' @ ' + item.started_at);
  renderActivityBadges(items);
  await boardroom.refresh();
}
function parseDepartmentBudgets(raw) {
  const departmentBudgets = {};
  raw.split(/\\n/).forEach(line => {
    const parts = line.split('=');
    const id = (parts[0] || '').trim();
    const amount = Number((parts[1] || '').trim());
    if (id && Number.isInteger(amount) && amount >= 0) departmentBudgets[id] = amount;
  });
  return departmentBudgets;
}
let dispatchOptionsCache = null;
function fillTemplateSelect(selectId, templates) {
  const select = document.getElementById(selectId);
  const current = select.value;
  select.innerHTML = '<option value="">Custom / free text</option>';
  (templates || []).forEach(template => {
    const option = document.createElement('option');
    option.value = template.id;
    option.textContent = template.label;
    option.dataset.body = template.body;
    select.appendChild(option);
  });
  if ([...select.options].some(option => option.value === current)) select.value = current;
}
function syncBudgetsTextarea() {
  const lines = [];
  document.querySelectorAll('#dispatch-dept-list .dispatch-dept-row').forEach(row => {
    const check = row.querySelector('input[type="checkbox"]');
    const budget = row.querySelector('input[data-budget]');
    if (check && check.checked && budget) {
      const amount = Number(budget.value);
      if (Number.isInteger(amount) && amount >= 0) lines.push(check.value + '=' + amount);
    }
  });
  document.getElementById('dispatch-budgets').value = lines.join('\\n');
  const total = lines.reduce((sum,line) => sum + Number(line.split('=').at(-1)), 0);
  document.getElementById('dispatch-total').textContent = lines.length + ' selected · $' + (total/100).toFixed(2) + ' total budget';
  updateDispatchSubmitGate();
}
let dispatchEnrollEnabled = false;
function updateDispatchSubmitGate() {
  const status = document.getElementById('dispatch-status');
  const submit = document.getElementById('dispatch-submit-btn');
  let blocked = false;
  document.querySelectorAll('#dispatch-dept-list .dispatch-dept-row').forEach(row => {
    const check = row.querySelector('input[type="checkbox"]');
    if (check && check.checked && check.dataset.dispatchable === 'false') blocked = true;
  });
  submit.disabled = blocked || !dispatchEnrollEnabled;
  if (blocked) status.textContent = 'Activate dormant departments before dispatch.';
}
function setDispatchEnrollEnabled(enabled) {
  dispatchEnrollEnabled = !!enabled;
  const notice = document.getElementById('dispatch-scope-notice');
  if (notice) notice.hidden = !!enabled;
  const recommend = document.getElementById('dispatch-recommend-btn');
  if (recommend) recommend.disabled = !enabled;
  document.querySelectorAll('[data-local-enroll]').forEach(btn => {
    btn.disabled = !enabled;
  });
  updateDispatchSubmitGate();
}
setDispatchEnrollEnabled(false);
function renderDispatchDepartments(options) {
  const host = document.getElementById('dispatch-dept-list');
  host.innerHTML = '';
  const presets = ((options.fields || {}).department_budgets || {}).presets_cents || [];
  const maxCents = ((options.fields || {}).department_budgets || {}).max_cents || 0;
  (options.departments || []).forEach(dept => {
    const row = document.createElement('div');
    row.className = 'dispatch-dept-row';
    const check = document.createElement('input');
    check.type = 'checkbox';
    check.value = dept.id;
    check.id = 'dispatch-dept-' + dept.id;
    check.dataset.dispatchable = dept.dispatchable ? 'true' : 'false';
    check.addEventListener('change', syncBudgetsTextarea);
    const label = document.createElement('label');
    label.htmlFor = check.id;
    label.textContent = dept.name + ' (' + dept.status + (dept.dispatchable ? '' : ' — Activate first') + ')';
    const budget = document.createElement('input');
    budget.type = 'number';
    budget.min = '0';
    budget.max = String(maxCents);
    budget.value = '0';
    budget.dataset.budget = dept.id;
    budget.setAttribute('aria-label', dept.name + ' budget cents');
    budget.addEventListener('input', syncBudgetsTextarea);
    const amounts = document.createElement('select');
    amounts.setAttribute('aria-label', dept.name + ' budget preset');
    for (const cents of [0,...presets.filter(n => n <= maxCents)]) {
      amounts.add(new Option('$' + (cents/100).toFixed(2), String(cents)));
    }
    amounts.add(new Option('Custom ¢', ''));
    budget.hidden = true;
    amounts.onchange = () => {
      check.checked = true;
      budget.hidden = amounts.value !== '';
      if (budget.hidden) budget.value = amounts.value;
      else budget.focus();
      syncBudgetsTextarea();
    };
    row.append(check,label,amounts,budget);
    host.appendChild(row);
  });
  syncBudgetsTextarea();
}
function renderValidValues(options) {
  const body = document.getElementById('dispatch-valid-values-body');
  const budgets = (options.fields || {}).department_budgets || {};
  const lines = [
    'max_cents=' + budgets.max_cents,
    'presets_cents=' + JSON.stringify(budgets.presets_cents || []),
    'departments=' + (options.departments || []).map(
      dept => dept.id + ':' + dept.status + (dept.dispatchable ? ':ok' : ':dormant')).join(', '),
  ];
  body.textContent = lines.join('\\n');
}
async function loadDispatchOptions() {
  const projectId = document.getElementById('dispatch-project').value.trim();
  const status = document.getElementById('dispatch-status');
  dispatchOptionsCache = null;
  for (const id of ['dispatch-brief-template','dispatch-criteria-template']) fillTemplateSelect(id, []);
  for (const id of ['dispatch-brief','dispatch-criteria','dispatch-budgets']) document.getElementById(id).value = '';
  document.getElementById('dispatch-dept-list').replaceChildren();
  syncBudgetsTextarea();
  if (!projectId) return;
  const res = await fetch('/api/v1/projects/' + encodeURIComponent(projectId) + '/dispatch-options', {headers});
  if (!res.ok) {
    status.textContent = await res.text();
    return;
  }
  const options = await res.json();
  if (document.getElementById('dispatch-project').value !== projectId) return;
  dispatchOptionsCache = options;
  fillTemplateSelect('dispatch-brief-template', dispatchOptionsCache.fields.brief.templates);
  fillTemplateSelect('dispatch-criteria-template', dispatchOptionsCache.fields.acceptance_criteria.templates);
  if (!document.getElementById('dispatch-brief').value) {
    document.getElementById('dispatch-brief').value = dispatchOptionsCache.brief_default || '';
  }
  renderDispatchDepartments(dispatchOptionsCache);
  renderValidValues(dispatchOptionsCache);
  status.textContent = 'Options loaded for ' + projectId + '.';
}
document.getElementById('dispatch-project').addEventListener('change', loadDispatchOptions);

document.getElementById('dispatch-brief-template').addEventListener('change', event => {
  const option = event.target.selectedOptions[0];
  if (option && option.dataset.body) document.getElementById('dispatch-brief').value = option.dataset.body;
});
document.getElementById('dispatch-criteria-template').addEventListener('change', event => {
  const option = event.target.selectedOptions[0];
  if (option && option.dataset.body) document.getElementById('dispatch-criteria').value = option.dataset.body;
});
document.getElementById('dispatch-recommend-btn').addEventListener('click', async () => {
  const projectId = document.getElementById('dispatch-project').value.trim();
  const status = document.getElementById('dispatch-status');
  if (!dispatchEnrollEnabled) {
    status.textContent = 'project.enroll required.';
    return;
  }
  if (!projectId) {
    status.textContent = 'Enter a project id first.';
    return;
  }
  if (!dispatchOptionsCache || dispatchOptionsCache.project_id !== projectId) {
    await loadDispatchOptions();
  }
  const res = await fetch('/api/v1/projects/' + encodeURIComponent(projectId) + '/dispatch-recommend', {
    method: 'POST',
    headers: {...headers, 'Content-Type': 'application/json', 'Idempotency-Key': 'desk-rec-' + Date.now()},
    body: JSON.stringify({payload: {use_live: true}})
  });
  if (res.status === 403) setDispatchEnrollEnabled(false);
  if (!res.ok) {
    status.textContent = await res.text();
    return;
  }
  const wrapped = await res.json();
  const body = wrapped.result || wrapped;
  if (document.getElementById('dispatch-project').value !== projectId) return;
  document.getElementById('dispatch-brief-template').value = '';
  document.getElementById('dispatch-criteria-template').value = '';
  document.getElementById('dispatch-brief').value = body.brief || '';
  document.getElementById('dispatch-criteria').value = body.acceptance_criteria || '';
  const recommended = new Map((body.departments || []).map(item => [item.id, item]));
  document.querySelectorAll('#dispatch-dept-list .dispatch-dept-row').forEach(row => {
    const check = row.querySelector('input[type="checkbox"]');
    const budget = row.querySelector('input[data-budget]');
    const item = recommended.get(check.value);
    if (item) {
      check.checked = !!item.recommended;
      budget.value = String(item.budget_cents || 0);
      const amounts = row.querySelector('select');
      amounts.value = budget.value;
      budget.hidden = !!amounts.value;
    } else {
      check.checked = false;
    }
  });
  syncBudgetsTextarea();
  const notes = (body.notes || []).join(', ');
  status.textContent = 'Recommendation source=' + body.source + (notes ? (' notes=' + notes) : '');
});
document.getElementById('dispatch-form').addEventListener('submit', async event => {
  event.preventDefault();
  syncBudgetsTextarea();
  const departmentBudgets = parseDepartmentBudgets(document.getElementById('dispatch-budgets').value);
  const status = document.getElementById('dispatch-status');
  if (!Object.keys(departmentBudgets).length) {
    status.textContent = 'Select at least one department with a budget.';
    return;
  }
  if (!dispatchEnrollEnabled) {
    status.textContent = 'project.enroll required.';
    return;
  }
  if (document.getElementById('dispatch-submit-btn').disabled) {
    status.textContent = 'Activate dormant departments before dispatch.';
    return;
  }
  const projectId = document.getElementById('dispatch-project').value.trim();
  const res = await fetch('/api/v1/projects/' + encodeURIComponent(projectId) + '/dispatch-brief', {
    method: 'POST',
    headers: {...headers, 'Content-Type': 'application/json', 'Idempotency-Key': 'desk-dispatch-' + Date.now()},
    body: JSON.stringify({payload: {
      brief: document.getElementById('dispatch-brief').value.trim(),
      acceptance_criteria: document.getElementById('dispatch-criteria').value.trim(),
      department_budgets: departmentBudgets
    }})
  });
  if (res.status === 403) setDispatchEnrollEnabled(false);
  status.textContent = res.ok ? 'Dispatch created.' : await res.text();
  if (res.ok) { event.target.reset(); dispatchOptionsCache = null; document.getElementById('dispatch-dept-list').innerHTML = ''; syncBudgetsTextarea(); load(); }
});
async function submitOrgCommand(form, path, payload, success) {
  const status = form.querySelector('span');
  const res = await fetch(path, {
    method: 'POST',
    headers: {...headers, 'Content-Type': 'application/json', 'Idempotency-Key': 'desk-org-' + Date.now()},
    body: JSON.stringify({payload})
  });
  const text = await res.text();
  if (res.status === 403) {
    setOrgMutateEnabled(false);
  }
  status.textContent = res.ok ? ' ' + success : ' ' + text;
  if (res.ok) { form.reset(); load(); }
}
let editingDepartmentId = null;
let orgDepartmentsCache = [];
function renderChainOfCommandPreview() {
  const tree = document.getElementById('desk-dept-coc-tree');
  if (!tree) return;
  const parentId = document.getElementById('desk-dept-parent')?.value || '';
  const name = document.getElementById('desk-dept-name')?.value.trim() || 'New Custom Department';
  const head = document.getElementById('desk-dept-head')?.value.trim() || 'Department Head';
  const esc = document.getElementById('desk-dept-escalation')?.value || 'owner';
  const rulesCnt = (document.getElementById('desk-dept-rules')?.value || '').split('\\n').filter(s => s.trim()).length;
  const goalsCnt = (document.getElementById('desk-dept-goals')?.value || '').split('\\n').filter(s => s.trim()).length;
  const parentDept = orgDepartmentsCache.find(d => d.id === parentId);
  tree.replaceChildren();
  const rootNode = document.createElement('div');
  rootNode.className = 'coc-node coc-root';
  rootNode.innerHTML = '<strong>Human Owner</strong> <span class="muted">· Root Authority</span>';
  const branch = document.createElement('div');
  branch.className = 'coc-branch';
  if (parentDept) {
    const pNode = document.createElement('div');
    pNode.className = 'coc-node coc-parent';
    pNode.textContent = parentDept.name + ' (' + parentDept.head_title + ')';
    branch.appendChild(pNode);
  } else {
    const eNode = document.createElement('div');
    eNode.className = 'coc-node coc-parent';
    eNode.textContent = 'Executive (CEO / Boardroom)';
    branch.appendChild(eNode);
  }
  const sub = document.createElement('div');
  sub.className = 'coc-branch';
  const curNode = document.createElement('div');
  curNode.className = 'coc-node coc-current';
  const strong = document.createElement('strong');
  strong.textContent = (editingDepartmentId ? '✎ ' : '★ ') + name;
  const meta = document.createElement('div');
  meta.className = 'muted';
  meta.style.fontSize = '0.76rem';
  meta.textContent = 'Head: ' + head + ' · Escalates to: ' + esc + ' · ' + rulesCnt + ' rules · ' + goalsCnt + ' goals';
  curNode.append(strong, meta);
  sub.appendChild(curNode);
  branch.appendChild(sub);
  tree.append(rootNode, branch);
}
function resetDepartmentBuilder() {
  editingDepartmentId = null;
  const form = document.getElementById('create-department-form');
  if (form) form.reset();
  const idInp = document.getElementById('desk-dept-id');
  if (idInp) idInp.readOnly = false;
  const heading = document.getElementById('desk-dept-form-heading');
  if (heading) heading.textContent = 'Create custom department';
  const btn = document.getElementById('desk-org-create-dept-submit');
  if (btn) btn.textContent = 'Create department';
  const cancelBtn = document.getElementById('desk-dept-cancel-edit');
  if (cancelBtn) cancelBtn.hidden = true;
  renderChainOfCommandPreview();
}
function loadDepartmentIntoBuilder(d) {
  editingDepartmentId = d.id;
  document.getElementById('desk-dept-id').value = d.id;
  document.getElementById('desk-dept-id').readOnly = true;
  document.getElementById('desk-dept-name').value = d.name || '';
  document.getElementById('desk-dept-head').value = d.head_title || '';
  document.getElementById('desk-dept-mission').value = d.mission || '';
  document.getElementById('desk-dept-room').value = d.room_type || 'research';
  document.getElementById('desk-dept-parent').value = d.parent_department_id || '';
  document.getElementById('desk-dept-escalation').value = (d.chain_of_command && d.chain_of_command.escalation_target) || 'owner';
  document.getElementById('desk-dept-context').value = d.context || '';
  document.getElementById('desk-dept-rules').value = (d.rules || []).join('\\n');
  document.getElementById('desk-dept-goals').value = (d.goals || []).map(g => typeof g === 'string' ? g : (g.title || '')).filter(Boolean).join('\\n');
  document.getElementById('desk-dept-positions').value = '';
  if (d.accent_color) document.getElementById('desk-dept-accent').value = d.accent_color;
  document.getElementById('desk-dept-active').checked = (d.status || 'active') === 'active';
  document.getElementById('desk-dept-form-heading').textContent = 'Edit department: ' + d.name;
  document.getElementById('desk-org-create-dept-submit').textContent = 'Save department updates';
  document.getElementById('desk-dept-cancel-edit').hidden = false;
  const acc = document.getElementById('custom-dept-accordion');
  if (acc) acc.open = true;
  renderChainOfCommandPreview();
  document.getElementById('create-department-form')?.scrollIntoView({behavior: 'smooth', block: 'center'});
}
['desk-dept-name','desk-dept-head','desk-dept-parent','desk-dept-escalation','desk-dept-rules','desk-dept-goals'].forEach(id => {
  const node = document.getElementById(id);
  if (!node) return;
  node.addEventListener('input', () => {
    if (id === 'desk-dept-name' && !editingDepartmentId) {
      const idEl = document.getElementById('desk-dept-id');
      if (idEl && !idEl.dataset.userEdited) {
        idEl.value = node.value.trim().toLowerCase().replace(/[^a-z0-9_-]+/g, '-').replace(/^[-_]+|[-_]+$/g, '').slice(0, 48);
      }
    }
    renderChainOfCommandPreview();
  });
  node.addEventListener('change', renderChainOfCommandPreview);
});
document.getElementById('desk-dept-id')?.addEventListener('input', e => {
  e.target.dataset.userEdited = e.target.value.trim() ? '1' : '';
});
document.getElementById('desk-dept-cancel-edit')?.addEventListener('click', resetDepartmentBuilder);
document.getElementById('create-department-form').addEventListener('submit', async event => {
  event.preventDefault();
  const parentId = document.getElementById('desk-dept-parent').value || null;
  const escalation = document.getElementById('desk-dept-escalation').value || 'owner';
  const rules = (document.getElementById('desk-dept-rules').value || '').split('\\n').map(s => s.trim()).filter(Boolean);
  const goals = (document.getElementById('desk-dept-goals').value || '').split('\\n').map(s => s.trim()).filter(Boolean);
  const starterPositions = (document.getElementById('desk-dept-positions').value || '').split(',').map(s => s.trim()).filter(Boolean);
  const payload = {
    name: document.getElementById('desk-dept-name').value.trim(),
    head_title: document.getElementById('desk-dept-head').value.trim(),
    mission: document.getElementById('desk-dept-mission').value.trim(),
    room_type: document.getElementById('desk-dept-room').value.trim(),
    initially_active: document.getElementById('desk-dept-active').checked,
    parent_department_id: parentId,
    context: document.getElementById('desk-dept-context').value.trim(),
    rules,
    goals,
    chain_of_command: {
      reports_to_seat_id: parentId ? ('seat:' + parentId) : 'seat:executive',
      escalation_target: escalation,
    },
    accent_color: document.getElementById('desk-dept-accent').value || null,
  };
  const status = event.target.querySelector('span');
  if (editingDepartmentId) {
    payload.status = payload.initially_active ? 'active' : 'dormant';
    const res = await fetch('/api/v1/org/departments/' + encodeURIComponent(editingDepartmentId), {
      method: 'PATCH',
      headers: {...headers, 'Content-Type': 'application/json', 'Idempotency-Key': 'desk-org-upd-' + Date.now()},
      body: JSON.stringify({payload}),
    });
    const text = await res.text();
    if (res.status === 403) setOrgMutateEnabled(false);
    if (status) status.textContent = res.ok ? ' Department updated.' : ' ' + text;
    if (res.ok) { resetDepartmentBuilder(); load(); }
    return;
  }
  payload.id = document.getElementById('desk-dept-id').value.trim();
  payload.measures = goals;
  payload.default_model_profile = 'mock-text';
  payload.starter_positions = starterPositions;
  payload.auto_place_room = document.getElementById('desk-dept-auto-place').checked;
  await submitOrgCommand(event.target, '/api/v1/org/departments', payload, 'Custom department created.');
  document.getElementById('desk-dept-id').dataset.userEdited = '';
  resetDepartmentBuilder();
});
document.getElementById('appoint-head-form').addEventListener('submit', async event => {
  event.preventDefault();
  await submitOrgCommand(event.target, '/api/v1/org/heads', {
    department_id: document.getElementById('desk-appoint-department').value.trim(),
    principal_id: document.getElementById('desk-appoint-principal').value.trim()
  }, 'Head appointed.');
});
document.getElementById('vacate-head-form').addEventListener('submit', async event => {
  event.preventDefault();
  await submitOrgCommand(event.target, '/api/v1/org/heads', {
    department_id: document.getElementById('desk-vacate-department').value.trim(),
    vacate: true
  }, 'Head vacated.');
});
document.getElementById('assign-position-form').addEventListener('submit', async event => {
  event.preventDefault();
  const reportsTo = document.getElementById('desk-position-reports-to').value.trim();
  const payload = {
    position_id: document.getElementById('desk-position-id').value.trim(),
    principal_id: document.getElementById('desk-position-principal').value.trim()
  };
  if (reportsTo) payload.reports_to_seat_id = reportsTo;
  await submitOrgCommand(event.target, '/api/v1/org/assignments', payload, 'Position assigned.');
});
document.getElementById('release-assignment-form').addEventListener('submit', async event => {
  event.preventDefault();
  await submitOrgCommand(event.target, '/api/v1/org/assignments', {
    assignment_id: document.getElementById('desk-release-assignment').value.trim(),
    release: true
  }, 'Assignment released.');
});
document.getElementById('create-position-form').addEventListener('submit', async event => {
  event.preventDefault();
  await submitOrgCommand(event.target, '/api/v1/org/positions', {
    department_id: document.getElementById('desk-create-pos-dept').value.trim(),
    title: document.getElementById('desk-create-pos-title').value.trim()
  }, 'Position created.');
});
document.getElementById('reorder-departments-form').addEventListener('submit', async event => {
  event.preventDefault();
  const status = event.target.querySelector('span');
  let items;
  try {
    items = JSON.parse(document.getElementById('desk-reorder-items').value);
  } catch (err) {
    status.textContent = ' Invalid JSON';
    return;
  }
  await submitOrgCommand(event.target, '/api/v1/org/departments/reorder', {items}, 'Departments reordered.');
});
document.getElementById('default-floorplan-btn').addEventListener('click', async () => {
  const status = document.getElementById('default-floorplan-status');
  if (!orgWriteEnabled) {
    status.textContent = ' organization.write required.';
    return;
  }
  const res = await fetch('/api/v1/floorplans/default', {
    method: 'POST',
    headers: {...headers, 'Content-Type': 'application/json', 'Idempotency-Key': 'desk-floor-default-' + Date.now()},
    body: JSON.stringify({payload: {}})
  });
  if (res.status === 403) setOrgMutateEnabled(false);
  status.textContent = res.ok ? ' Default floorplan created.' : ' ' + await res.text();
  if (res.ok) load();
});
const consultantReviewBtn = document.getElementById('consultant-run-review-btn');
if (consultantReviewBtn) {
  consultantReviewBtn.addEventListener('click', async () => {
    const status = document.getElementById('consultant-review-status');
    status.textContent = ' Running offline heuristic review…';
    const res = await fetch('/api/v1/consultant/reviews/run', {
      method: 'POST',
      headers: {...headers, 'Content-Type': 'application/json', 'Idempotency-Key': 'desk-consultant-review-' + Date.now()},
      body: JSON.stringify({payload: {trigger_kind: 'manual'}})
    });
    const text = await res.text();
    if (!res.ok) {
      status.textContent = ' ' + text;
      return;
    }
    try {
      const body = JSON.parse(text);
      const count = (((body.result || {}).review || {}).findings || []).length;
      status.textContent = ' Review complete: ' + count + ' finding(s).';
    } catch (e) {
      status.textContent = ' Review complete.';
    }
  });
}
document.getElementById('staffing-scan-btn').addEventListener('click', async () => {
  const status = document.getElementById('staffing-scan-status');
  if (!orgWriteEnabled) {
    status.textContent = ' organization.write required.';
    return;
  }
  const res = await fetch('/api/v1/staffing-proposals/scan', {
    method: 'POST',
    headers: {...headers, 'Content-Type': 'application/json', 'Idempotency-Key': 'desk-staffing-scan-' + Date.now()},
    body: JSON.stringify({payload: {}})
  });
  if (res.status === 403) setOrgMutateEnabled(false);
  status.textContent = res.ok ? ' Scan complete.' : ' ' + await res.text();
  if (res.ok) load();
});
function renderCrossDept(items) {
  const list = document.getElementById('cross-dept-list');
  list.innerHTML = '';
  if (!(items || []).length) {
    const li = document.createElement('li');
    li.className = 'muted';
    li.textContent = 'No cross-department requests.';
    list.appendChild(li);
    return;
  }
  (items || []).forEach(item => {
    const li = document.createElement('li');
    li.appendChild(document.createTextNode(
      item.id.slice(0, 8) + ' — ' + item.requesting_department_id + ' → ' +
      item.delivering_department_id + ' — ' + item.status + ' — ' + item.subject + ' '));
    if (item.status === 'pending_acceptance') {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'chip';
      btn.textContent = 'Accept';
      btn.setAttribute('data-org-write', '');
      btn.disabled = !orgWriteEnabled;
      btn.addEventListener('click', async () => {
        const res = await fetch('/api/v1/cross-department-requests/' + item.id + '/accept', {
          method: 'POST',
          headers: {...headers, 'Content-Type': 'application/json', 'Idempotency-Key': 'xd-accept-' + item.id},
          body: JSON.stringify({payload: {}})
        });
        const text = await res.text();
        if (res.status === 403) setOrgMutateEnabled(false);
        if (!res.ok) { alert(text); return; }
        load();
      });
      li.appendChild(btn);
    }
    const discuss = document.createElement('button');
    discuss.type = 'button';
    discuss.className = 'chip';
    discuss.textContent = 'Discuss in boardroom';
    discuss.onclick = () => {
      deskFeatures.navigateToSection('hq');
      boardroom.invite(item);
    };
    li.appendChild(discuss);
    list.appendChild(li);
  });
}
function renderPromotions(items) {
  const list = document.getElementById('promotion-list');
  list.innerHTML = '';
  if (!(items || []).length) {
    const li = document.createElement('li');
    li.className = 'muted';
    li.textContent = 'No pending promotions.';
    list.appendChild(li);
    return;
  }
  items.forEach(promotion => {
    const li = document.createElement('li');
    li.appendChild(document.createTextNode(
      promotion.employee_id + ' — ' + promotion.from_level + ' → ' +
      promotion.to_level + ' — ' + promotion.status + ' '));
    ['approved', 'rejected'].forEach(decision => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'chip';
      button.textContent = decision === 'approved' ? 'Approve' : 'Reject';
      button.setAttribute('data-org-write', '');
      button.disabled = !orgWriteEnabled;
      button.addEventListener('click', async () => {
        const res = await fetch(
          '/api/v1/promotions/' + promotion.id + '/decision',
          {
            method: 'POST',
            headers: {...headers, 'Content-Type': 'application/json',
              'Idempotency-Key': 'desk-promo-' + promotion.id + '-' + decision},
            body: JSON.stringify({payload: {decision}})
          }
        );
        if (res.status === 403) setOrgMutateEnabled(false);
        if (!res.ok) { alert(await res.text()); return; }
        load();
      });
      li.appendChild(button);
    });
    list.appendChild(li);
  });
}
document.getElementById('cross-dept-create-form').addEventListener('submit', async event => {
  event.preventDefault();
  const dueLocal = document.getElementById('xd-due').value;
  const dueAt = dueLocal ? new Date(dueLocal).toISOString() : '';
  await submitOrgCommand(event.target, '/api/v1/cross-department-requests', {
    project_id: document.getElementById('xd-project').value.trim(),
    requesting_department_id: document.getElementById('xd-requesting').value.trim(),
    delivering_department_id: document.getElementById('xd-delivering').value.trim(),
    subject: document.getElementById('xd-subject').value.trim(),
    brief: document.getElementById('xd-brief').value.trim(),
    acceptance_criteria: document.getElementById('xd-accept').value.trim(),
    budget_owner: document.getElementById('xd-budget-owner').value.trim(),
    budget_cents: Number(document.getElementById('xd-budget').value),
    due_at: dueAt,
    escalation_path: document.getElementById('xd-escalation').value.trim()
  }, 'Cross-department request created.');
});
document.getElementById('division-proposal-form').addEventListener('submit', async event => {
  event.preventDefault();
  await submitOrgCommand(event.target, '/api/v1/divisions/proposals', {
    pack_id: document.getElementById('division-pack-id').value.trim(),
    name: document.getElementById('division-name').value.trim(),
    mode: document.getElementById('division-mode').value
  }, 'Division proposed.');
});
document.getElementById('objective-create-form').addEventListener('submit', async event => {
  event.preventDefault();
  const rawTarget = document.getElementById('objective-target').value.trim();
  let target = {};
  try {
    if (rawTarget) target = JSON.parse(rawTarget);
  } catch (error) {
    event.target.querySelector('span').textContent = ' Target must be valid JSON.';
    return;
  }
  const dueValue = document.getElementById('objective-due-at').value;
  const payload = {
    title: document.getElementById('objective-title').value.trim(),
    due_at: new Date(dueValue).toISOString(),
    target
  };
  const divisionId = document.getElementById('objective-division').value.trim();
  if (divisionId) payload.division_id = divisionId;
  await submitOrgCommand(
    event.target, '/api/v1/objectives', payload, 'Objective created.');
});
document.getElementById('desk-finance-invoice-month').addEventListener('click', () => {
  const now = new Date();
  const start = new Date(now.getFullYear(), now.getMonth(), 1, 0, 0);
  const end = new Date(now.getFullYear(), now.getMonth() + 1, 1, 0, 0);
  document.getElementById('desk-finance-invoice-start').value = toFinanceLocalValue(start.toISOString());
  document.getElementById('desk-finance-invoice-end').value = toFinanceLocalValue(end.toISOString());
});
document.getElementById('desk-finance-period-30d').addEventListener('click', () => {
  const start = new Date();
  const end = new Date(start);
  end.setDate(end.getDate() + 30);
  document.getElementById('desk-finance-period-start').value = toFinanceLocalValue(start.toISOString());
  document.getElementById('desk-finance-period-end').value = toFinanceLocalValue(end.toISOString());
});
document.getElementById('desk-finance-adjustment-kind').addEventListener('change', () => {
  const kind = document.getElementById('desk-finance-adjustment-kind').value;
  document.getElementById('desk-finance-adjustment-amount').disabled =
    (kind !== 'partial_credit' && kind !== 'refund');
});
const csvForm = document.getElementById('finance-provider-csv-form');
if (csvForm) {
  csvForm.addEventListener('submit', async event => {
    event.preventDefault();
    const status = document.getElementById('finance-provider-csv-status');
    try {
      const csvText = document.getElementById('desk-finance-provider-csv').value;
      const body = await postFinanceCommand(
        '/api/v1/finance/provider-invoices/import-csv',
        {csv_text: csvText},
        'desk-finance-provider-csv-' + Date.now(),
      );
      const count = ((body && body.result) ? body.result.imported_count : 0) || 0;
      status.textContent = ' Imported ' + count + ' provider invoice(s).';
      document.getElementById('desk-finance-provider-csv').value = '';
      await loadFinance();
    } catch (error) {
      status.textContent = ' ' + (error instanceof Error ? error.message : String(error));
    }
  });
}
document.getElementById('finance-provider-invoice-form').addEventListener('submit', async event => {
  event.preventDefault();
  const status = document.getElementById('finance-provider-invoice-status');
  try {
    const note = document.getElementById('desk-finance-provider-note').value.trim();
    const payload = {
      provider: document.getElementById('desk-finance-provider-name').value.trim(),
      external_id: document.getElementById('desk-finance-provider-external-id').value.trim(),
      total_cents: Number(document.getElementById('desk-finance-provider-total').value),
      issued_at: fromFinanceLocalValue(document.getElementById('desk-finance-provider-issued').value),
    };
    if (note) payload.note = note;
    await postFinanceCommand(
      '/api/v1/finance/provider-invoices',
      payload,
      'desk-finance-provider-inv-' + Date.now(),
    );
    status.textContent = ' Provider invoice created.';
    event.target.reset();
    await loadFinance();
  } catch (error) {
    status.textContent = ' ' + (error instanceof Error ? error.message : String(error));
  }
});
document.getElementById('finance-provider-invoice-allocate-form').addEventListener('submit', async event => {
  event.preventDefault();
  const status = document.getElementById('finance-provider-allocate-status');
  try {
    const invoiceId = document.getElementById('desk-finance-provider-invoice-select').value;
    const billedCostId = document.getElementById('desk-finance-provider-billed-cost').value;
    const allocated = Number(document.getElementById('desk-finance-provider-allocated').value);
    if (!invoiceId) throw new Error('Select a provider invoice.');
    if (!billedCostId) throw new Error('Select a billed cost.');
    if (!Number.isFinite(allocated) || allocated < 0) {
      throw new Error('Allocated cents must be a non-negative number.');
    }
    await postFinanceCommand(
      '/api/v1/finance/provider-invoices/' + encodeURIComponent(invoiceId) + '/allocations',
      {billed_cost_id: billedCostId, allocated_cents: allocated},
      'desk-finance-provider-alloc-' + Date.now(),
    );
    status.textContent = ' Allocation recorded.';
    document.getElementById('desk-finance-provider-allocated').value = '';
    await loadFinance();
  } catch (error) {
    status.textContent = ' ' + (error instanceof Error ? error.message : String(error));
  }
});
document.getElementById('finance-invoice-form').addEventListener('submit', async event => {
  event.preventDefault();
  const status = document.getElementById('finance-invoice-status');
  try {
    await postFinanceCommand(
      '/api/v1/finance/invoices',
      {
        period_start: fromFinanceLocalValue(document.getElementById('desk-finance-invoice-start').value),
        period_end: fromFinanceLocalValue(document.getElementById('desk-finance-invoice-end').value),
      },
      'desk-finance-inv-' + Date.now(),
    );
    status.textContent = ' Invoice created.';
    event.target.reset();
    await loadFinance();
  } catch (error) {
    status.textContent = ' ' + (error instanceof Error ? error.message : String(error));
  }
});
document.getElementById('finance-adjustment-form').addEventListener('submit', async event => {
  event.preventDefault();
  const status = document.getElementById('finance-adjustment-status');
  try {
    const kind = document.getElementById('desk-finance-adjustment-kind').value;
    const billedCostId = document.getElementById('desk-finance-billed-cost').value;
    const reason = document.getElementById('desk-finance-adjustment-reason').value.trim();
    if (!billedCostId) throw new Error('Select a creditable billed cost.');
    if (!reason) throw new Error('Reason is required.');
    const payload = {kind, billed_cost_id: billedCostId, reason};
    if (kind === 'partial_credit' || kind === 'refund') {
      const amount = Number(document.getElementById('desk-finance-adjustment-amount').value);
      const selected = financeBilledCosts.find(item => item.id === billedCostId);
      if (!Number.isFinite(amount) || amount <= 0) throw new Error('Amount must be greater than zero.');
      if (selected && amount > selected.remaining_creditable_cents) {
        throw new Error('Amount exceeds the remaining creditable amount.');
      }
      payload.amount_cents = amount;
    }
    await postFinanceCommand(
      '/api/v1/finance/adjustments',
      payload,
      'desk-finance-adj-' + Date.now(),
    );
    status.textContent = ' Adjustment recorded.';
    document.getElementById('desk-finance-adjustment-amount').value = '';
    document.getElementById('desk-finance-adjustment-reason').value = '';
    await loadFinance();
  } catch (error) {
    status.textContent = ' ' + (error instanceof Error ? error.message : String(error));
  }
});
document.getElementById('finance-period-form').addEventListener('submit', async event => {
  event.preventDefault();
  const status = document.getElementById('finance-period-status');
  try {
    await postFinanceCommand(
      '/api/v1/finance/budget-periods',
      {
        scope: 'company',
        period_start: fromFinanceLocalValue(document.getElementById('desk-finance-period-start').value),
        period_end: fromFinanceLocalValue(document.getElementById('desk-finance-period-end').value),
        limit_cents: Number(document.getElementById('desk-finance-period-limit').value),
      },
      'desk-finance-period-' + Date.now(),
    );
    status.textContent = ' Budget period set.';
    await loadFinance();
  } catch (error) {
    status.textContent = ' ' + (error instanceof Error ? error.message : String(error));
  }
});
document.getElementById('desk-finance-adjustment-amount').disabled =
  (document.getElementById('desk-finance-adjustment-kind').value !== 'partial_credit'
    && document.getElementById('desk-finance-adjustment-kind').value !== 'refund');
function setHqView(mode) {
  if (worldEngine && worldEngine.setMode) {
    worldEngine.setMode(mode);
    return;
  }
  const setSvgVis = (id, show) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.hidden = !show;
    if (show) el.removeAttribute('hidden'); else el.setAttribute('hidden', '');
    el.style.display = show ? '' : 'none';
  };
  setSvgVis('iso', mode === 'iso');
  setSvgVis('floor', mode === 'plan');
  setSvgVis('room-list', mode === 'list');
  document.querySelectorAll('[data-hq-view]').forEach(btn => {
    btn.classList.toggle('active', btn.getAttribute('data-hq-view') === mode);
  });
}
document.querySelectorAll('[data-hq-view]').forEach(btn => {
  btn.addEventListener('click', () => setHqView(btn.getAttribute('data-hq-view')));
});
let pairAccessLevel = 'admin';
let pairingLevels = [];
function renderPairLevels() {
  const row = document.getElementById('pair-levels');
  const summary = document.getElementById('pair-level-summary');
  row.innerHTML = '';
  pairingLevels.forEach(level => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'chip' + (level.id === pairAccessLevel ? ' active' : '');
    btn.textContent = level.label;
    btn.addEventListener('click', () => {
      pairAccessLevel = level.id;
      renderPairLevels();
    });
    row.appendChild(btn);
  });
  const active = pairingLevels.find(l => l.id === pairAccessLevel);
  summary.textContent = active ? active.summary + ' Scopes: ' + (active.scopes || []).join(', ') : '';
}
async function loadRemoteAccess() {
  const res = await fetch('/api/v1/remote-access', {headers});
  if (!res.ok) return;
  const body = await res.json();
  pairingLevels = body.pairing_levels || [];
  if (pairingLevels.length && !pairingLevels.some(l => l.id === pairAccessLevel)) {
    pairAccessLevel = pairingLevels[pairingLevels.length - 1].id;
  }
  renderPairLevels();
  const status = document.getElementById('pair-remote-status');
  const parts = [];
  if (body.recommended_url) parts.push('URL ' + body.recommended_url);
  if (body.tailnet_ipv4) parts.push('Tailscale ' + body.tailnet_ipv4);
  parts.push(body.auth_key_configured ? 'Tailscale auth key configured' : 'Tailscale auth key not configured');
  status.textContent = parts.join(' · ');
  renderPairedDevices(body.paired_devices || []);
}
function renderPairedDevices(devices) {
  const list = document.getElementById('pair-devices');
  list.innerHTML = '';
  if (!devices.length) {
    const li = document.createElement('li');
    li.textContent = 'No active paired devices.';
    list.appendChild(li);
    return;
  }
  devices.forEach(device => {
    const li = document.createElement('li');
    li.textContent = device.label + ' · ' + device.principal_id + ' · since ' + (device.redeemed_at || '?');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'chip';
    btn.textContent = 'Revoke';
    btn.addEventListener('click', async () => {
      if (!window.confirm('Revoke ' + device.principal_id + '?')) return;
      const res = await fetch('/api/v1/remote-access/revoke/' + encodeURIComponent(device.principal_id), {
        method: 'POST',
        headers: {...headers, 'Content-Type': 'application/json', 'Idempotency-Key': 'revoke-' + device.principal_id},
        body: JSON.stringify({payload: {}})
      });
      if (!res.ok) {
        const body = await res.json();
        alert(body.detail || 'Revoke failed');
        return;
      }
      loadRemoteAccess();
    });
    li.appendChild(document.createTextNode(' '));
    li.appendChild(btn);
    list.appendChild(li);
  });
}
document.getElementById('pair-btn').addEventListener('click', async () => {
  const res = await fetch('/api/v1/remote-access/pairing', {
    method: 'POST',
    headers: {...headers, 'Content-Type': 'application/json', 'Idempotency-Key': 'pair-' + Date.now()},
    body: JSON.stringify({payload: {access_level: pairAccessLevel}})
  });
  const body = await res.json();
  const box = document.getElementById('pair-qr');
  const url = document.getElementById('pair-url');
  if (!res.ok) {
    box.textContent = body.detail || 'Pairing failed';
    url.textContent = '';
    return;
  }
  const result = body.result || body;
  box.innerHTML = result.qr_svg || '';
  const level = result.label || pairAccessLevel;
  url.textContent = (result.pair_url || '') + ' · ' + level + ' · expires ' + (result.expires_at || '');
});
function renderRoomStaffChips(detail) {
  const staffHost = document.getElementById('room-staff-chips');
  if (!staffHost) return;
  staffHost.innerHTML = '';
  (detail.staff || []).forEach(member => {
    const chip = document.createElement('button');
    chip.type = 'button';
    chip.className = 'hq-staff-chip';
    chip.setAttribute('data-worker-id', member.id);
    if (window.FSWorldSprites) {
      chip.appendChild(window.FSWorldSprites.renderPortraitSvg({
        employee_id: member.id, display_name: member.display_name, sprite: member.sprite || null
      }, {size: 26, reducedMotion: true}));
    }
    const span = document.createElement('span');
    span.textContent = member.display_name + ' · ' + member.position_id;
    chip.appendChild(span);
    chip.addEventListener('click', () => openWorkerCard(member.id));
    staffHost.appendChild(chip);
  });
}
function renderRoomActions(detail, panel) {
  const actionsHost = document.getElementById('room-actions');
  if (!actionsHost) return;
  actionsHost.innerHTML = '';
  if (!detail.room || !detail.room.floorplan_id) return;
  const delBtn = document.createElement('button');
  delBtn.type = 'button';
  delBtn.className = 'chip';
  delBtn.setAttribute('data-org-write', '1');
  delBtn.disabled = !orgWriteEnabled || !!detail.room.source_expansion_id;
  delBtn.textContent = detail.room.source_expansion_id ? 'Expansion-bound (protected)' : 'Remove room';
  if (!detail.room.source_expansion_id) {
    delBtn.addEventListener('click', async () => {
      if (!worldEngine) return;
      const out = await worldEngine.removeRoom(detail.room.floorplan_id, detail.room.id);
      if (out.ok) panel.hidden = true;
      else alert(out.message);
    });
  }
  actionsHost.appendChild(delBtn);
}
async function openRoom(roomId) {
  const panel = document.getElementById('room-detail');
  const facts = document.getElementById('room-facts');
  const titleEl = document.getElementById('room-title');
  const res = await fetch('/api/v1/headquarters/rooms/' + encodeURIComponent(roomId), {headers});
  const detail = await res.json();
  if (!res.ok) {
    panel.hidden = false;
    if (titleEl) titleEl.textContent = 'Room';
    document.getElementById('room-purpose').textContent = detail.detail || 'Room not found';
    facts.innerHTML = '';
    renderRoomStaffChips({staff: []});
    renderRoomActions({}, panel);
    if (worldEngine && worldEngine.syncInspectorGrid) worldEngine.syncInspectorGrid();
    return;
  }
  panel.hidden = false;
  if (titleEl) titleEl.textContent = (detail.room.label || detail.room.room_type || detail.room.id);
  document.getElementById('room-purpose').textContent = detail.purpose;
  const lines = [
    detail.room.id + ' — ' + detail.room.status + ' — '
      + (detail.room.room_type || detail.room.source_project),
    'Simulated spend: ' + detail.costs.simulated_spend_cents + '¢ reserved '
      + detail.costs.reserved_cents + '¢',
    'Seat: ' + (detail.room.seat ? (detail.room.seat.status + ' (' + (detail.room.seat.principal_id || 'vacant') + ')') : 'none'),
    'Active sessions: ' + listed(detail.activity, a => a.kind + ' (' + (a.participants || []).join('/') + ')'),
    'Tasks: ' + listed(detail.tasks, t => t.id + ' [' + t.status + ']'),
    'Queue: ' + listed(detail.queue, q => q.task_id + ' (' + q.status + ')'),
    'Staff: ' + listed(detail.staff, s => s.display_name + ' (' + s.position_id + ')'),
    'Deliverables: ' + listed(detail.deliverables, d => d.hash.slice(0,12)),
    'Models: ' + listed(detail.model_assignments || detail.models, m => m.profile_id),
    'Decisions: ' + listed(detail.decisions, d => d.kind),
    detail.occupancy_note
  ];
  facts.innerHTML = '';
  lines.forEach(line => { const li = document.createElement('li'); li.textContent = line; facts.appendChild(li); });
  renderRoomStaffChips(detail);
  renderRoomActions(detail, panel);
  if (worldEngine && worldEngine.syncInspectorGrid) worldEngine.syncInspectorGrid();
}
async function openWorkerCard(employeeId) {
  if (deskFeatures) deskFeatures.navigateToSection('hq');
  const panel = document.getElementById('worker-card');
  const facts = document.getElementById('worker-facts');
  const portraitHost = document.getElementById('worker-portrait-host');
  const studioHost = document.getElementById('worker-studio-host');
  const [res, ladderRes] = await Promise.all([
    fetch('/api/v1/workers/' + encodeURIComponent(employeeId) + '/card', {headers}),
    fetch('/api/v1/employees/' + encodeURIComponent(employeeId) + '/ladder', {headers})
  ]);
  const card = await res.json();
  const ladder = ladderRes.ok ? await ladderRes.json() : null;
  panel.hidden = false;
  panel.scrollIntoView({block:"nearest"});
  if (worldEngine && worldEngine.syncInspectorGrid) worldEngine.syncInspectorGrid();
  facts.innerHTML = '';
  if (portraitHost) portraitHost.innerHTML = '';
  if (studioHost) studioHost.innerHTML = '';
  if (!res.ok) {
    document.getElementById('worker-name').textContent = 'Worker';
    document.getElementById('worker-headline').textContent =
      card.detail || 'Worker not found';
    return;
  }
  document.getElementById('worker-name').textContent =
    card.identity.display_name;
  document.getElementById('worker-headline').textContent =
    card.identity.headline || card.identity.position_id;
  const lines = [
    'Viewpoint: ' + (card.viewpoint || 'not set'),
    'Strengths: ' + listed(card.strengths, value => value),
    'Skills: ' + listed(card.skills, skill => skill.name),
    'Positions: ' + listed(
      card.position_assignments, assignment => assignment.title),
    'Career level: ' + (
      ladder && ladder.current_level
        ? ladder.current_level.title + ' (L' + ladder.current_level.level_index + ')'
        : 'not assigned'),
    'Sprite: ' + (card.sprite
      ? (card.sprite.sprite_set + ' · ' + (card.sprite.body || 'round') + ' · ' + (card.sprite.palette || 'cosmic'))
      : 'neutral placeholder')
  ];
  lines.forEach(line => {
    const li = document.createElement('li');
    li.textContent = line;
    facts.appendChild(li);
  });
  if (worldEngine && worldEngine.renderWorkerStudio) {
    worldEngine.renderWorkerStudio(studioHost, card, {
      onSaved: () => openWorkerCard(employeeId)
    });
  } else if (portraitHost && window.FSWorldSprites) {
    portraitHost.appendChild(window.FSWorldSprites.renderPortraitSvg({
      employee_id: card.identity.id, display_name: card.identity.display_name, sprite: card.sprite
    }, {size: 108}));
  }
}
function renderHeadInbox(items) {
  const list = document.getElementById('head-inbox-list');
  list.innerHTML = '';
  if (!items.length) {
    const li = document.createElement('li');
    li.className = 'muted';
    li.textContent = 'No open head dispatches.';
    list.appendChild(li);
    return;
  }
  items.forEach(dispatch => {
    const li = document.createElement('li');
    li.appendChild(document.createTextNode(
      dispatch.project_id + ' · ' + dispatch.department_id + ' · ' + dispatch.status
      + ' · budget ' + dispatch.budget_cents + '¢'));
    if (dispatch.status === 'queued_for_head') {
      const form = document.createElement('form');
      form.className = 'compact';
      form.innerHTML = '<label>Assignee<select name="assignee" required></select></label>'
        + '<label>Action<select name="action" required></select></label>'
        + '<label>Cost (¢)<input name="cost" type="number" min="0" value="0" required></label>'
        + '<button class="chip" type="submit">Assign</button><span class="muted"></span>';
      const eligible = dispatch.options || [];
      const picker = form.elements.assignee;
      for (const person of eligible) picker.add(new Option(person.id, person.id));
      picker.onchange = () => {
        const person = eligible.find(p => p.id === picker.value);
        form.elements.action.replaceChildren(...(person?.actions || []).map(a => new Option(a, a)));
      };
      picker.onchange();
      if (!eligible.length) {
        form.querySelector('span').textContent = 'Grant a project action to an assignee first.';
        form.querySelector('button').disabled = true;
      }
      form.addEventListener('submit', async event => {
        event.preventDefault();
        const fields = new FormData(form);
        const res = await fetch(
          '/api/v1/dispatches/' + encodeURIComponent(dispatch.id) + '/assign',
          {
            method: 'POST',
            headers: {...headers, 'Content-Type': 'application/json', 'Idempotency-Key': 'desk-assign-' + dispatch.id},
            body: JSON.stringify({payload: {
              assignee: fields.get('assignee'),
              action: fields.get('action'),
              cost_cents: Number(fields.get('cost'))
            }})
          }
        );
        form.querySelector('span').textContent = res.ok ? ' Assigned.' : ' ' + await res.text();
        if (res.ok) load();
      });
      li.appendChild(form);
    }
    list.appendChild(li);
  });
}
function renderStaffingProposals(items) {
  const list = document.getElementById('staffing-proposal-list');
  list.innerHTML = '';
  if (!items.length) {
    const li = document.createElement('li');
    li.className = 'muted';
    li.textContent = 'No pending staffing proposals.';
    list.appendChild(li);
    return;
  }
  items.forEach(proposal => {
    const li = document.createElement('li');
    li.appendChild(document.createTextNode(
      proposal.kind + ' · ' + proposal.position_id + ' · '
      + proposal.cost_estimate_cents + '¢ · ' + proposal.rationale + ' '));
    ['approved', 'rejected'].forEach(decision => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'chip';
      button.textContent = decision === 'approved' ? 'Approve' : 'Reject';
      button.setAttribute('data-org-write', '');
      button.disabled = !orgWriteEnabled;
      button.addEventListener('click', async () => {
        const res = await fetch(
          '/api/v1/staffing-proposals/' + proposal.id + '/decision',
          {
            method: 'POST',
            headers: {...headers, 'Content-Type': 'application/json',
              'Idempotency-Key': 'desk-staffing-' + proposal.id + '-' + decision},
            body: JSON.stringify({payload: {decision}})
          }
        );
        if (res.status === 403) setOrgMutateEnabled(false);
        if (!res.ok) { alert(await res.text()); return; }
        load();
      });
      li.appendChild(button);
    });
    list.appendChild(li);
  });
}
function renderDivisions(items) {
  const list = document.getElementById('division-list');
  list.innerHTML = '';
  if (!items.length) {
    const li = document.createElement('li');
    li.className = 'muted';
    li.textContent = 'No division proposals.';
    list.appendChild(li);
    return;
  }
  items.forEach(division => {
    const li = document.createElement('li');
    const label = document.createElement('span');
    label.textContent = division.name + ' — ' + division.industry_pack_id +
      ' — ' + division.mode + ' — ' + division.status;
    li.appendChild(label);
    if (division.status === 'proposed') {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'chip';
      button.textContent = 'Activate (CEO)';
      button.style.marginLeft = '0.5rem';
      button.setAttribute('data-org-write', '');
      button.disabled = !orgWriteEnabled;
      button.addEventListener('click', async () => {
        const res = await fetch('/api/v1/divisions/' + division.id + '/activate', {
          method: 'POST',
          headers: {...headers, 'Content-Type': 'application/json',
            'Idempotency-Key': 'desk-division-activate-' + division.id},
          body: JSON.stringify({payload: {}})
        });
        if (res.status === 403) setOrgMutateEnabled(false);
        if (!res.ok) { alert(await res.text()); return; }
        load();
      });
      li.appendChild(button);
    }
    list.appendChild(li);
  });
}
function renderObjectives(items) {
  const list = document.getElementById('objective-list');
  list.innerHTML = '';
  if (!items.length) {
    const li = document.createElement('li');
    li.className = 'muted';
    li.textContent = 'No objectives.';
    list.appendChild(li);
    return;
  }
  items.forEach(objective => {
    const li = document.createElement('li');
    li.appendChild(document.createTextNode(
      objective.title + ' — due ' + objective.due_at + ' — ' + objective.status + ' '));
    if (objective.status === 'open') {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'chip';
      button.textContent = 'Close';
      button.setAttribute('data-org-write', '');
      button.disabled = !orgWriteEnabled;
      button.addEventListener('click', async () => {
        const res = await fetch('/api/v1/objectives/' + objective.id + '/close', {
          method: 'POST',
          headers: {...headers, 'Content-Type': 'application/json',
            'Idempotency-Key': 'desk-objective-close-' + objective.id},
          body: JSON.stringify({payload: {}})
        });
        const text = await res.text();
        if (res.status === 403) setOrgMutateEnabled(false);
        if (!res.ok) { alert(text); return; }
        load();
      });
      li.appendChild(button);
    }
    list.appendChild(li);
  });
}
async function load() {
  if (window.FSDeskFeatures && !deskFeatures) {
    deskFeatures = window.FSDeskFeatures.create({
      getHeaders: () => headers,
      onReloadAll: () => load(),
      onOpenWorker: id => openWorkerCard(id),
      onInspectorToggle: () => { if (worldEngine && worldEngine.syncInspectorGrid) worldEngine.syncInspectorGrid(); },
      onShowHq: () => { if (worldEngine && worldEngine.resize3D) worldEngine.resize3D(); },
      onApiConnectionChanged: () => {
        if (settingsUi && settingsUi.refresh) settingsUi.refresh();
        if (recruitingUi && recruitingUi.refresh) recruitingUi.refresh();
      },
    });
  }
  if (window.FSRecruitingUI && !recruitingUi) {
    recruitingUi = window.FSRecruitingUI.create({
      getHeaders: () => headers,
      onReloadAll: () => load(),
      onJumpToRoom: (deptId, empId) => {
        if (deskFeatures && deskFeatures.navigateToSection) deskFeatures.navigateToSection('hq');
        const targetRoom = (headquartersRooms || []).find(r => r.department_id === deptId) || (headquartersRooms || [])[0];
        if (targetRoom && worldEngine && worldEngine.zoomToRoomById) {
          setTimeout(() => {
            worldEngine.zoomToRoomById(targetRoom.id);
            if (empId && worldEngine.open3DWorkerHud) {
              setTimeout(() => worldEngine.open3DWorkerHud(empId), 350);
            }
          }, 120);
        }
      },
    });
  }
  await applyFinancePauseFromSession();
  const status = await fetch('/api/v1/company', {headers});
  const statusText = await status.text();
  document.getElementById('status-json').textContent = statusText;
  try {
    const statusObj = JSON.parse(statusText);
    if (deskFeatures) deskFeatures.renderStatusKpis(statusObj);
  } catch (e) {}
  const hq = await fetch('/api/v1/headquarters', {headers});
  const data = hq.ok ? await hq.json() : null;
  if (data) {
    headquartersRooms = data.rooms || [];
    if (deskFeatures) deskFeatures.renderExpansions(data.expansions || []);
  }
  // Render the Interactive HQ World floorplan immediately once /api/v1/headquarters returns
  // so no downstream panel error or slow fetch can ever leave the floorplan blank.
  if (window.FSWorldEngine) {
    if (!worldEngine) {
      worldEngine = window.FSWorldEngine.create({
        getHeaders: () => headers,
        onOpenRoom: id => openRoom(id),
        onOpenWorker: id => openWorkerCard(id),
        onReloadAll: () => load(),
        onOrgWriteRevoked: () => setOrgMutateEnabled(false),
      });
      worldEngine.setMode(window.FSWorld3D ? '3d' : 'iso');
      worldEngine.connectEventStream();
      window.__worldEngine = worldEngine;
    }
    worldEngine.setOrgWriteEnabled(orgWriteEnabled);
    if (data) worldEngine.setData(data);
    worldEngine.syncInspectorGrid();
  }
  const list = document.getElementById('room-list');
  if (data) {
    list.innerHTML = '';
  }
  const hasFloorplan = !!data && (data.rooms || []).some(room => !!room.floorplan_id);
  const requirements = document.getElementById('unmet-requirements');
  if (data) {
    requirements.innerHTML = '';
    (data.unmet_requirements || []).forEach(gap => {
      const chip = document.createElement('span');
      chip.className = 'chip tag-warning';
      chip.textContent = gap.department_id + ': needs ' + gap.required_room_type
        + ' (' + gap.actual_capacity + '/' + gap.min_capacity + ')';
      requirements.appendChild(chip);
    });
    (data.rooms||[]).forEach(room => {
      const li = document.createElement('li');
      const btn = document.createElement('button');
      btn.className = 'room';
      btn.type = 'button';
      btn.textContent = room.id + ' — ' + (room.label || room.status)
        + ' — ' + (room.room_type || room.source_project);
      btn.addEventListener('click', () => openRoom(room.id));
      li.appendChild(btn);
      list.appendChild(li);
    });
  }
  const cons = await fetch('/api/v1/consultant-proposals', {headers});
  const cj = await cons.json();
  if (deskFeatures) deskFeatures.renderConsultantProposals(cj.proposals||[]);
  else fill('consultant-list', cj.proposals||[], p => ((p.body && p.body.title) ? p.body.title : p.id) + ' — ' + p.status);
  try {
    const measuresRes = await fetch('/api/v1/work-orders/measurements', {headers});
    const measuresJ = await measuresRes.json().catch(() => ({}));
    renderConsultantMeasures(measuresRes.ok ? (measuresJ.items || []) : []);
  } catch (e) {
    renderConsultantMeasures([]);
  }
  const inbox = await fetch('/api/v1/decisions/inbox', {headers});
  const ij = await inbox.json();
  if (deskFeatures) deskFeatures.renderDecisionsInbox(ij.items||[]);
  else fill('proposal-list', ij.items||[], item => item.kind + ' — ' + item.title);
  const projects = await fetch('/api/v1/projects', {headers});
  const pj = await projects.json();
  if (deskFeatures) deskFeatures.renderProjects(pj.projects||[]);
  else fill('project-list', pj.projects||[], p => p.id + ' — ' + (p.brief || p.status || ''));
  const localReposEl = document.getElementById('local-repo-list');
  localReposEl.innerHTML = '';
  let localRepoCandidates = [];
  try {
    const lr = await fetch('/api/v1/local-repos', {headers});
    const lj = await lr.json();
    localRepoCandidates = lj.candidates || [];
    if (!lr.ok) {
      const li = document.createElement('li');
      li.textContent = 'local-repos unavailable';
      localReposEl.appendChild(li);
    } else if (!localRepoCandidates.length) {
      const li = document.createElement('li');
      li.className = 'muted';
      li.textContent = 'No folders under ' + (lj.root || 'local repos/');
      localReposEl.appendChild(li);
    } else {
      localRepoCandidates.forEach(c => {
        const li = document.createElement('li');
        const label = document.createElement('span');
        label.textContent = c.id + ' — ' + (c.enrolled ? 'enrolled' : 'not enrolled')
          + (c.has_git ? ' · git' : '')
          + (c.remote_url ? ' · ' + c.remote_url : '');
        li.appendChild(label);
        if (!c.enrolled) {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'chip';
          btn.textContent = 'Enroll';
          btn.setAttribute('data-local-enroll', '1');
          btn.disabled = !dispatchEnrollEnabled;
          btn.style.marginLeft = '0.5rem';
          btn.addEventListener('click', async () => {
            if (!dispatchEnrollEnabled) { alert('project.enroll required.'); return; }
            const res = await fetch('/api/v1/projects', {
              method: 'POST',
              headers: Object.assign({'Content-Type': 'application/json', 'Idempotency-Key': 'local-enroll-' + c.id}, headers),
              body: JSON.stringify({payload: {id: c.id, brief: c.remote_url || ('Local repo ' + c.path)}}),
            });
            if (res.status === 403) setDispatchEnrollEnabled(false);
            if (!res.ok) { alert(await res.text()); return; }
            load();
          });
          li.appendChild(btn);
        }
        localReposEl.appendChild(li);
      });
    }
  } catch (e) {
    const li = document.createElement('li');
    li.textContent = 'local-repos unavailable';
    localReposEl.appendChild(li);
  }
  const org = await fetch('/api/v1/org', {headers});
  const oj = await org.json();
  orgDepartmentsCache = oj.departments || [];
  const parentSel = document.getElementById('desk-dept-parent');
  if (parentSel) {
    const curVal = parentSel.value;
    parentSel.replaceChildren(
      new Option('Executive / Root (Top-Level)', ''),
      ...orgDepartmentsCache.map(d => new Option(d.name + ' (' + d.head_title + ')', d.id))
    );
    if ([...parentSel.options].some(o => o.value === curVal)) parentSel.value = curVal;
  }
  renderChainOfCommandPreview();
  const orgListEl = document.getElementById('org-list');
  if (orgListEl) {
    orgListEl.replaceChildren();
    orgDepartmentsCache.forEach(d => {
      const li = document.createElement('li');
      li.className = 'org-dept-row';
      const seat = d.seat || {};
      const origin = d.origin || 'seed';
      const status = d.status || (d.initially_active ? 'active' : 'dormant');
      const roster = listed(d.assignments, a => a.principal_id + ' (' + a.position_id + ')');
      const extras = [];
      if (d.parent_department_id) extras.push('reports to ' + d.parent_department_id);
      if ((d.rules || []).length) extras.push(d.rules.length + ' rules');
      if ((d.goals || []).length) extras.push(d.goals.length + ' goals');
      const span = document.createElement('span');
      span.textContent = d.id + ' — ' + d.name + ' — ' + status + ' (' + origin + ') — seat ' +
        (seat.status || 'vacant') + ' — ' + (seat.principal_id || 'vacant') +
        ' — order ' + (d.display_order ?? 0) + (extras.length ? ' — ' + extras.join(', ') : '') +
        ' — roster: ' + roster;
      li.appendChild(span);
      if (orgWriteEnabled) {
        const editBtn = document.createElement('button');
        editBtn.type = 'button';
        editBtn.className = 'chip';
        editBtn.style.marginLeft = '0.5rem';
        editBtn.textContent = 'Edit';
        editBtn.addEventListener('click', () => loadDepartmentIntoBuilder(d));
        li.appendChild(editBtn);
      }
      orgListEl.appendChild(li);
    });
  }
  const packs = await fetch('/api/v1/industry-packs', {headers});
  const packsj = await packs.json();
  fill('industry-pack-list', packsj.industry_packs || [], pack =>
    pack.id + ' — ' + pack.industry + ' — minimal ' +
    pack.minimal_departments.length + ' / full ' + pack.full_departments.length);
  const divisions = await fetch('/api/v1/divisions', {headers});
  const divisionsj = await divisions.json();
  renderDivisions(divisionsj.divisions || []);
  const scorecard = await fetch('/api/v1/scorecard', {headers});
  const scorecardj = await scorecard.json();
  document.getElementById('scorecard-metrics').textContent =
    JSON.stringify(scorecardj.metrics || {}, null, 2);
  if (deskFeatures) deskFeatures.renderScorecardKpis(scorecardj.metrics || {});
  const objectives = await fetch('/api/v1/objectives', {headers});
  const objectivesj = await objectives.json();
  renderObjectives(objectivesj.items || []);
  const headInbox = await fetch('/api/v1/inbox/head', {headers});
  const hij = await headInbox.json();
  renderHeadInbox(hij.items || []);
  const peoplej = canReadDevelopment
    ? await (await fetch('/api/v1/hr/development', {headers})).json()
    : {employees: headquartersRooms.flatMap(r => r.workers || [])};
  const peopleList = peoplej.employees || peoplej.assignments || [];
  repoWork.populate(pj.projects || [], oj.departments || []);
  guidedDesk.populate(pj.projects || [], oj.departments || [], packsj.industry_packs || [], divisionsj.divisions || [], peopleList);
  if (boardroom && boardroom.setRoster) boardroom.setRoster(peopleList, oj.departments || []);
  if (deskFeatures) deskFeatures.renderPeopleCards(peopleList);
  else fill('people-list', peopleList, p => (p.display_name || p.employee_id || p.id) + ' — ' + (p.position_id || p.status || ''));
  const promotions = await fetch('/api/v1/promotions?status=pending', {headers});
  const promotionsj = await promotions.json();
  renderPromotions(promotionsj.items || []);
  const staffing = await fetch(
    '/api/v1/staffing-proposals?status=pending', {headers});
  const staffingj = await staffing.json();
  renderStaffingProposals(staffingj.items || []);
  const crossDept = await fetch('/api/v1/cross-department-requests', {headers});
  const crossDeptj = await crossDept.json();
  renderCrossDept(crossDeptj.items || []);
  const briefs = await fetch('/api/v1/impact-briefs', {headers});
  const bj = await briefs.json();
  fill('intelligence-list', bj.briefs||[], b => {
    let summary = '';
    try { summary = (JSON.parse(b.body||'{}').affected_summary) || ''; } catch (e) { summary = ''; }
    return (b.id||'').slice(0,12) + ' — ' + (b.status||'') + (summary ? ' — ' + summary : '');
  });
  document.getElementById('metric-projects').textContent = pad((pj.projects||[]).length);
  document.getElementById('metric-decisions').textContent = pad((ij.items||[]).length);
  document.getElementById('metric-departments').textContent = pad((oj.departments||[]).length);
  await Promise.all([
    loadFinance(),
    deskFeatures ? deskFeatures.refreshExtraPanels() : Promise.resolve(),
  ]);
  if (window.FSSettingsUI) {
    if (!settingsUi) {
      settingsUi = window.FSSettingsUI.create({
        getHeaders: () => headers,
        onReloadAll: () => load(),
        onPauseRevoked: () => setFinanceMutateEnabled(false),
        onModelRevoked: () => {
          modelAssignEnabled = false;
          if (settingsUi) settingsUi.setScopes({pause: deskPauseEnabled, modelAssign: false, enroll: dispatchEnrollEnabled});
        },
      });
    }
    settingsUi.setScopes({pause: deskPauseEnabled, modelAssign: modelAssignEnabled, enroll: dispatchEnrollEnabled});
    await settingsUi.refresh();
  }
  let spriteSetsCatalog = [];
  try {
    const ssRes = await fetch('/api/v1/sprite-sets', {headers});
    if (ssRes.ok) {
      const ssj = await ssRes.json();
      spriteSetsCatalog = ssj.sprite_sets || [];
    }
  } catch (e) { spriteSetsCatalog = []; }
  if (recruitingUi) {
    recruitingUi.setCanWrite(orgWriteEnabled);
    recruitingUi.setSpriteSets(spriteSetsCatalog);
    await recruitingUi.refresh();
  }
  if (window.createOfficeMetricsUI) {
    if (!window.__officeMetricsUi) {
      window.__officeMetricsUi = window.createOfficeMetricsUI({
        getHeaders: () => headers,
        onFocusDepartment: (deptId) => {
          const targetRoom = (headquartersRooms || []).find(r => r.department_id === deptId);
          if (window.FSApp && targetRoom) {
            window.FSApp.go('office/room/' + encodeURIComponent(targetRoom.id));
            return;
          }
          if (deskFeatures && deskFeatures.navigateToSection) deskFeatures.navigateToSection('hq');
          if (targetRoom && worldEngine && worldEngine.focusRoom) worldEngine.focusRoom(targetRoom.id);
        },
      });
      ['hq-harmony-pill', 'hq-efficiency-pill'].forEach(pid => {
        document.getElementById(pid)?.addEventListener('click', () => {
          if (window.FSApp) { window.FSApp.go('settings/advanced/metrics'); return; }
          if (deskFeatures && deskFeatures.navigateToSection) deskFeatures.navigateToSection('office-metrics');
        });
      });
    }
    window.__officeMetricsUi.refresh();
  }
  if (window.createProjectWizard) {
    if (!window.__projectWizard) {
      window.__projectWizard = window.createProjectWizard({
        getHeaders: () => headers,
        onLaunched: () => load(),
        onViewProject: async (projectId) => {
          await load();
          if (window.FSApp && projectId) {
            window.FSApp.go('projects/' + encodeURIComponent(projectId));
            return;
          }
          if (deskFeatures && deskFeatures.navigateToSection) deskFeatures.navigateToSection('projects');
          if (projectId && deskFeatures && deskFeatures.openProjectDrawer) {
            setTimeout(() => deskFeatures.openProjectDrawer(projectId), 120);
          }
        },
        onKickoffBoardroom: (projectId, briefText) => {
          if (window.FSApp) window.FSApp.go('office');
          else if (deskFeatures && deskFeatures.navigateToSection) deskFeatures.navigateToSection('hq');
          if (boardroom && boardroom.invite) {
            boardroom.invite({
              project_id: projectId,
              subject: 'Kickoff: ' + projectId,
              brief: briefText || '',
              acceptance_criteria: 'Confirm kickoff tasks and QC gates.',
              requesting_department_id: 'engineering',
              delivering_department_id: 'quality',
            });
          }
        },
      });
      document.querySelectorAll('[data-open-project-wizard]').forEach(btn => {
        btn.addEventListener('click', () => window.__projectWizard.open());
      });
    }
    window.__projectWizard.setWrite(dispatchEnrollEnabled);
    window.__projectWizard.setContext({ departments: orgDepartmentsCache, localRepos: localRepoCandidates });
  }
  if (window.createOtaUpdatesUI) {
    if (!window.__otaUi) {
      window.__otaUi = window.createOtaUpdatesUI({
        getHeaders: () => headers,
        onOpenPanel: () => {
          if (window.FSApp) { window.FSApp.go('settings/advanced/updates'); return; }
          if (deskFeatures && deskFeatures.navigateToSection) deskFeatures.navigateToSection('ota-updates-panel');
        },
      });
    }
    window.__otaUi.setWrite(deskPauseEnabled);
    window.__otaUi.refresh(true);
  }
  if (window.FSFieldHelp) window.FSFieldHelp.scan(document);
  if (window.FSWorldEngine && worldEngine) {
    worldEngine.setOrgWriteEnabled(orgWriteEnabled);
    worldEngine.setSpriteSets(spriteSetsCatalog);
    if (data) worldEngine.setData(data);
    await loadActivity();
    window.dispatchEvent(new Event('fs-desk-loaded'));
    return;
  }
  const svg = document.getElementById('floor');
  svg.innerHTML = '';
  const iso = document.getElementById('iso');
  iso.innerHTML = '';
  function enableTileActivation(el, handler, label) {
    el.setAttribute('tabindex', '0');
    el.setAttribute('role', 'button');
    if (label) el.setAttribute('aria-label', label);
    el.addEventListener('click', handler);
    el.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        handler(event);
      }
    });
  }
  function ns(name) { return document.createElementNS('http://www.w3.org/2000/svg', name); }
  if (hasFloorplan) {
    const plan = (data.floorplans || []).find(
      item => item.id === data.rooms[0].floorplan_id) || data.floorplans[0];
    const inset = 4;
    const cellW = (200 - inset * 2) / plan.grid_cols;
    const cellH = (80 - inset * 2) / plan.grid_rows;
    (data.rooms || []).filter(room => room.floorplan_id === plan.id).forEach(room => {
      const x = inset + room.grid_x * cellW;
      const y = inset + room.grid_y * cellH;
      const r = ns('rect');
      r.setAttribute('x', x); r.setAttribute('y', y);
      r.setAttribute('width', room.width * cellW);
      r.setAttribute('height', room.height * cellH);
      r.setAttribute('fill', '#1d4ed8'); r.setAttribute('stroke', '#93c5fd');
      r.setAttribute('data-room-id', room.id);
      enableTileActivation(r, () => openRoom(room.id), room.room_type || room.id);
      svg.appendChild(r);
      const t = ns('text');
      t.setAttribute('x', x + 2); t.setAttribute('y', y + Math.min(9, cellH - 1));
      t.setAttribute('fill', '#eee'); t.setAttribute('font-size', '5');
      t.textContent = room.room_type;
      svg.appendChild(t);
      (room.workers || []).forEach((worker, index) => {
        const marker = ns('circle');
        marker.setAttribute('cx', x + 6 + index * 7);
        marker.setAttribute('cy', y + room.height * cellH - 6);
        marker.setAttribute('r', '3');
        marker.setAttribute(
          'fill', worker.sprite ? '#34d399' : '#9aa8c0');
        marker.setAttribute('stroke', '#e8eef8');
        marker.setAttribute('data-worker-id', worker.employee_id);
        enableTileActivation(marker, event => {
          if (event && event.stopPropagation) event.stopPropagation();
          openWorkerCard(worker.employee_id);
        }, worker.display_name || worker.employee_id);
        svg.appendChild(marker);
      });
    });
    setHqView('plan');
  }
  const expansionRooms = hasFloorplan ? (data.expansions || []) : (data.rooms || []);
  expansionRooms.forEach((room, i) => {
    const col = i % 4, row = Math.floor(i / 4);
    const ix = 100 + (col - row) * 28, iy = 28 + (col + row) * 16;
    const built = room.status === 'built';
    const h = built ? 16 : 6;
    const g = ns('g');
    g.setAttribute('data-room-id', room.id);
    if (built) g.setAttribute('class', 'iso-rise');
    enableTileActivation(g, () => openRoom(room.id), room.room_type || room.status || room.id);
    const top = ns('polygon');
    top.setAttribute('points', [ix,iy-h, ix+24,iy-h+12, ix,iy-h+24, ix-24,iy-h+12].join(' '));
    top.setAttribute('fill', built ? '#3b82f6' : '#2a2040');
    top.setAttribute('stroke', built ? '#93c5fd' : '#8b5cf6');
    const left = ns('polygon');
    left.setAttribute('points', [ix-24,iy-h+12, ix,iy-h+24, ix,iy+24, ix-24,iy+12].join(' '));
    left.setAttribute('fill', built ? '#1e3a8a' : '#1a1630');
    const right = ns('polygon');
    right.setAttribute('points', [ix+24,iy-h+12, ix,iy-h+24, ix,iy+24, ix+24,iy+12].join(' '));
    right.setAttribute('fill', built ? '#1d4ed8' : '#161225');
    const label = ns('text');
    label.setAttribute('x', ix-10); label.setAttribute('y', iy-h+16);
    label.setAttribute('fill', '#eee'); label.setAttribute('font-size', '6');
    label.textContent = room.status;
    g.appendChild(left); g.appendChild(right); g.appendChild(top); g.appendChild(label);
    if (built) {
      const furniture = ns('g');
      furniture.setAttribute('class', 'iso-furniture');
      const kind = furnitureKind(room.room_type || room.source_project || '');
      furniture.setAttribute('data-furniture', kind);
      furniture.setAttribute('data-room-id', room.id);
      drawFurniture(furniture, kind, ix, iy - h);
      g.appendChild(furniture);
    }
    iso.appendChild(g);
  });
  if (!hasFloorplan) setHqView('iso');
  await loadActivity();
}
function furnitureKind(roomType) {
  const t = String(roomType || '').toLowerCase();
  if (t.includes('engine') || t.includes('hardware') || t.includes('dev')) return 'workstation';
  if (t.includes('executive') || t.includes('ceo') || t.includes('board')) return 'conference';
  if (t.includes('ops') || t.includes('infra') || t.includes('server')) return 'rack';
  if (t.includes('market')) return 'campaign';
  return 'desk';
}
function drawFurniture(g, kind, ix, iy) {
  const ns = (name) => document.createElementNS('http://www.w3.org/2000/svg', name);
  if (kind === 'workstation') {
    const desk = ns('rect');
    desk.setAttribute('x', ix - 6); desk.setAttribute('y', iy + 6);
    desk.setAttribute('width', '12'); desk.setAttribute('height', '4');
    desk.setAttribute('fill', '#94a3b8');
    const mon = ns('rect');
    mon.setAttribute('x', ix - 3); mon.setAttribute('y', iy + 2);
    mon.setAttribute('width', '6'); mon.setAttribute('height', '4');
    mon.setAttribute('fill', '#cbd5e1');
    g.appendChild(desk); g.appendChild(mon);
  } else if (kind === 'conference') {
    const table = ns('ellipse');
    table.setAttribute('cx', ix); table.setAttribute('cy', iy + 8);
    table.setAttribute('rx', '10'); table.setAttribute('ry', '4');
    table.setAttribute('fill', '#a8a29e');
    g.appendChild(table);
  } else if (kind === 'rack') {
    const rack = ns('rect');
    rack.setAttribute('x', ix - 4); rack.setAttribute('y', iy + 2);
    rack.setAttribute('width', '8'); rack.setAttribute('height', '10');
    rack.setAttribute('fill', '#64748b');
    g.appendChild(rack);
  } else if (kind === 'campaign') {
    const podium = ns('path');
    podium.setAttribute('class', 'campaign-podium');
    podium.setAttribute(
      'd',
      `M ${ix-7} ${iy+8} L ${ix} ${iy+5} L ${ix+7} ${iy+8} L ${ix} ${iy+12} Z`
    );
    podium.setAttribute('fill', '#64748b');
    podium.setAttribute('stroke', '#cbd5e1');
    podium.setAttribute('stroke-width', '0.5');
    const pole = ns('rect');
    pole.setAttribute('x', ix + 4); pole.setAttribute('y', iy - 5);
    pole.setAttribute('width', '1'); pole.setAttribute('height', '14');
    pole.setAttribute('fill', '#cbd5e1');
    const banner = ns('path');
    banner.setAttribute('class', 'campaign-banner');
    banner.setAttribute(
      'd',
      `M ${ix+5} ${iy-5} L ${ix+13} ${iy-2} L ${ix+10} ${iy+1} L ${ix+13} ${iy+4} L ${ix+5} ${iy+2} Z`
    );
    banner.setAttribute('fill', '#38bdf8');
    banner.setAttribute('stroke', '#bae6fd');
    banner.setAttribute('stroke-width', '0.5');
    g.appendChild(podium); g.appendChild(pole); g.appendChild(banner);
  } else {
    const desk = ns('rect');
    desk.setAttribute('x', ix - 5); desk.setAttribute('y', iy + 7);
    desk.setAttribute('width', '10'); desk.setAttribute('height', '3');
    desk.setAttribute('fill', '#78716c');
    g.appendChild(desk);
  }
}
async function loadDeskVersion() {
  const el = document.getElementById('desk-version');
  if (!el) return;
  try {
    const res = await fetch('/api/v1/health');
    if (!res.ok) { el.textContent = 'version unavailable'; return; }
    const body = await res.json();
    el.textContent = body.version ? ('v' + body.version) : 'version unavailable';
  } catch (err) {
    el.textContent = 'version unavailable';
  }
}
loadDeskVersion();
async function bootDeskAuth() {
  try {
    const res = await fetch('/api/v1/auth/mode', {headers, credentials: 'same-origin'});
    if (res.ok) {
      const mode = await res.json();
      applyAuthModeUi(mode);
      if (mode.fstech_auth_enabled && !mode.authenticated && !window.__FSTECH_CORP_DEMO__) {
        return;
      }
    }
  } catch (e) {}
  loadRemoteAccess();
  await load();
}
bootDeskAuth().catch(err => { document.getElementById('status-json').textContent = String(err); });
setInterval(loadActivity, 10000);
async function loadDiagnostics() {
  const host = document.getElementById('diag-blocks');
  host.innerHTML = 'Loading…';
  const probes = [
    ['health', '/api/v1/health'],
    ['workers', '/api/v1/workers/status'],
    ['model', '/api/v1/model/status'],
    ['github', '/api/v1/github/status'],
    ['push', '/api/v1/push/status'],
    ['chatdev', '/api/v1/chatdev/status'],
    ['feeds', '/api/v1/feeds'],
    ['slos', '/api/v1/slos'],
    ['local-repos', '/api/v1/local-repos'],
  ];
  const parts = await Promise.all(probes.map(async ([label, path]) => {
    try {
      const res = await fetch(path, {headers});
      const text = await res.text();
      let body = text;
      try { body = JSON.stringify(JSON.parse(text), null, 2); } catch (e) {}
      return {label, ok: res.ok, body: res.ok ? body : (res.status + ': ' + text)};
    } catch (e) {
      return {label, ok: false, body: String(e)};
    }
  }));
  host.innerHTML = '';
  parts.forEach(p => {
    const wrap = document.createElement('div');
    wrap.style.marginTop = '0.75rem';
    const h = document.createElement('h3');
    h.textContent = p.label + (p.ok ? '' : ' (unavailable)');
    const pre = document.createElement('pre');
    pre.textContent = p.body;
    wrap.appendChild(h);
    wrap.appendChild(pre);
    host.appendChild(wrap);
  });
}
document.getElementById('diag-refresh').addEventListener('click', () => loadDiagnostics());
loadDiagnostics().catch(() => {});
</script>
<script src="/static/hq/app-shell.js"></script>
<script src="/static/hq/app-pages.js"></script>
<script src="/static/hq/app-investments.js"></script>
<script src="/static/hq/app-money.js"></script>
</body>
</html>
"""

WELCOME_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>FS-Corporation</title>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"/>
<meta name="theme-color" content="#0d0e11"/>
<meta name="apple-mobile-web-app-capable" content="yes"/>
<meta name="mobile-web-app-capable" content="yes"/>
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent"/>
<meta name="apple-mobile-web-app-title" content="FS-Corporation"/>
<meta name="application-name" content="FS-Corporation"/>
<link rel="manifest" href="/desk-manifest.webmanifest"/>
<link rel="icon" type="image/png" sizes="32x32" href="/static/icons/favicon-32.png"/>
<link rel="icon" type="image/png" sizes="192x192" href="/static/icons/icon-192.png"/>
<link rel="icon" href="/favicon.ico" sizes="any"/>
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png"/>
<link rel="stylesheet" href="/static/cosmic-glass-tokens.css"/>
<link rel="stylesheet" href="/static/brand-fonts.css"/>
<link rel="preload" href="/static/fonts/syne-latin-700-normal.woff2" as="font" type="font/woff2" crossorigin/>
<link rel="preload" href="/static/fonts/manrope-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin/>
<link rel="stylesheet" href="/static/welcome.css"/>
</head>
<body data-theme="cosmic-glass">
<svg class="constellation" viewBox="0 0 1200 760" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
  <defs>
    <pattern id="constellation-grid" width="72" height="72" patternUnits="userSpaceOnUse">
      <path class="constellation-grid" d="M 72 0 L 0 0 0 72"/>
    </pattern>
    <linearGradient id="constellation-glow" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#3b82f6"/>
      <stop offset=".52" stop-color="#8b5cf6"/>
      <stop offset="1" stop-color="#34d399"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="760" fill="url(#constellation-grid)"/>
  <g class="constellation-lines">
    <path d="M72 166 214 98 338 202 492 126 638 232 814 138 964 236 1136 142"/>
    <path d="M36 556 190 474 350 584 520 456 684 572 866 444 1042 548 1184 462"/>
    <path d="M214 98 190 474M492 126 520 456M814 138 866 444M964 236 1042 548"/>
  </g>
  <g class="constellation-stars">
    <circle cx="72" cy="166" r="2.2"/><circle cx="214" cy="98" r="3.2"/>
    <circle cx="338" cy="202" r="1.8"/><circle cx="492" cy="126" r="2.6"/>
    <circle cx="638" cy="232" r="1.9"/><circle cx="814" cy="138" r="3"/>
    <circle cx="964" cy="236" r="2.1"/><circle cx="1136" cy="142" r="2.7"/>
    <circle cx="36" cy="556" r="1.8"/><circle cx="190" cy="474" r="2.8"/>
    <circle cx="350" cy="584" r="2.2"/><circle cx="520" cy="456" r="3.1"/>
    <circle cx="684" cy="572" r="1.8"/><circle cx="866" cy="444" r="2.6"/>
    <circle cx="1042" cy="548" r="2.1"/><circle cx="1184" cy="462" r="2.8"/>
  </g>
</svg>
<main class="hero">
  <p class="brand">FS-Corporation</p>
  <h1>A persistent AI company built on ChatDev</h1>
  <p class="support">Offline starter — owner-operated, fail-closed integrations until you configure them.</p>
  <div class="ctas">
    <a class="primary" href="/">Open companion</a>
    <a href="/desk">CEO desk</a>
  </div>
</main>
</body>
</html>
"""


class Command(BaseModel):
    expected_policy_version: int | None = None
    payload: dict = Field(default_factory=dict)


class FsTechLoginBody(BaseModel):
    identifier: str = ""
    password: str = ""


def _json(data, code=200):
    return JSONResponse(status_code=code, content=data)


DESKTOP_COOKIE_NAME = "fscorp_desktop_session"
_DESKTOP_PROXY_HEADERS = (
    "x-forwarded-for",
    "x-forwarded-host",
    "x-real-ip",
    "forwarded",
    "cf-connecting-ip",
)
_LOOPBACK_CLIENT_HOSTS = frozenset({"127.0.0.1", "::1", "localhost", "testclient"})
_LOOPBACK_HOST_NAMES = frozenset({"127.0.0.1", "::1", "localhost", "testserver"})

_current_fstech_ident: contextvars.ContextVar[dict | None] = contextvars.ContextVar(
    "_current_fstech_ident", default=None
)
_current_fstech_denied: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "_current_fstech_denied", default=None
)
_current_desktop_ident: contextvars.ContextVar[dict | None] = contextvars.ContextVar(
    "_current_desktop_ident", default=None
)


def create_app(
    company: Company,
    *,
    rate_limit=None,
    fstech_auth: FsTechAuthClient | None = None,
    desktop_mode: bool = False,
) -> FastAPI:
    shutdown_flag = threading.Event()
    shutdown_state: dict[str, object] = {"loop": None, "event": None}

    def signal_shutdown() -> None:
        shutdown_flag.set()
        loop = shutdown_state.get("loop")
        ev = shutdown_state.get("event")
        if isinstance(loop, asyncio.AbstractEventLoop) and isinstance(ev, asyncio.Event) and not loop.is_closed():
            try:
                loop.call_soon_threadsafe(ev.set)
            except RuntimeError:
                pass

    @contextlib.asynccontextmanager
    async def _lifespan(_app: FastAPI):
        shutdown_state["loop"] = asyncio.get_running_loop()
        ev = asyncio.Event()
        if shutdown_flag.is_set():
            ev.set()
        shutdown_state["event"] = ev
        try:
            yield
        finally:
            signal_shutdown()

    app = FastAPI(title="FS-Corporation", version=__version__, lifespan=_lifespan)
    app.state.company = company
    app.state.shutdown_flag = shutdown_flag
    app.state.signal_shutdown = signal_shutdown
    fstech_client = fstech_auth if fstech_auth is not None else FsTechAuthClient()
    app.state.fstech_auth = fstech_client
    desktop_session_enabled = bool(desktop_mode) and not fstech_client.enabled
    app.state.desktop_mode = desktop_session_enabled
    _desktop_secret = secrets.token_bytes(32) if desktop_session_enabled else b""
    if ASSETS_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(ASSETS_DIR)), name="static")
    if rate_limit is None:
        rate_limit = RateLimitPolicy(
            authenticated_limit=int(
                company.effective_setting("FS_CORP_RATE_LIMIT_AUTH")
            ),
            unauthenticated_limit=int(
                company.effective_setting("FS_CORP_RATE_LIMIT_UNAUTH")
            ),
            window_sec=float(
                company.effective_setting("FS_CORP_RATE_LIMIT_WINDOW_SEC")
            ),
        )
    limiter = RateLimiter(policy=coerce_policy(rate_limit))
    app.state.rate_limiter = limiter
    if os.environ.get("FS_CORP_ALLOW_CORS") == "1":
        from fastapi.middleware.cors import CORSMiddleware
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[
                "http://127.0.0.1:4173",
                "http://localhost:4173",
                "http://127.0.0.1:5173",
                "http://localhost:5173",
            ],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    desk = ConsultantDesk(company)

    def _resolve_fstech_for_request(request: Request):
        """Resolve an fs-tech.io session from cookie or Bearer header when enabled."""
        if not fstech_client.enabled:
            return None, None
        raw_auth = request.headers.get("authorization") or ""
        bearer = raw_auth.split(" ", 1)[1].strip() if raw_auth.lower().startswith("bearer ") else ""
        if bearer and company.identity_for_token(bearer):
            # Local owner/paired token takes precedence with zero external call
            return None, None
        cookie_tok = (request.cookies.get(FSTECH_COOKIE_NAME) or "").strip()
        candidate = (bearer if bearer and bearer != "fstech-sso-session" else "") or cookie_tok
        if not candidate:
            return None, None
        return fstech_client.verify_session(candidate, ceo_actor=company.ceo)

    def _desktop_loopback_eligible(request: Request) -> bool:
        """True only for direct loopback connections to a native local desktop server."""
        if not desktop_session_enabled or fstech_client.enabled:
            return False
        for hdr in _DESKTOP_PROXY_HEADERS:
            if request.headers.get(hdr):
                return False
        client_host = (request.client.host if request.client else "").strip().lower()
        if client_host not in _LOOPBACK_CLIENT_HOSTS:
            return False
        raw_host = (request.headers.get("host") or "").strip()
        if raw_host:
            try:
                host_name = (urlsplit(f"http://{raw_host}").hostname or "").strip().lower()
            except ValueError:
                return False
        else:
            host_name = (request.url.hostname or "").strip().lower()
        return host_name in _LOOPBACK_HOST_NAMES

    def _owner_token_hash() -> str | None:
        row = company.db.execute(
            "SELECT token_hash FROM identities WHERE principal_id=? AND kind='owner'",
            (company.ceo,),
        ).fetchone()
        return str(row["token_hash"]) if row and row["token_hash"] else None

    def _sign_desktop_sid(sid: str, owner_hash: str) -> str:
        return hmac.new(
            _desktop_secret,
            f"v1:{sid}:{owner_hash}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def _mint_desktop_cookie() -> str | None:
        if not desktop_session_enabled or not _desktop_secret:
            return None
        owner_hash = _owner_token_hash()
        if not owner_hash:
            return None
        sid = secrets.token_urlsafe(24)
        sig = _sign_desktop_sid(sid, owner_hash)
        return f"v1.{sid}.{sig}"

    def _verify_desktop_cookie(raw_cookie: str) -> bool:
        if not desktop_session_enabled or not _desktop_secret or not raw_cookie:
            return False
        parts = raw_cookie.strip().split(".")
        if len(parts) != 3 or parts[0] != "v1" or not parts[1] or not parts[2]:
            return False
        owner_hash = _owner_token_hash()
        if not owner_hash:
            return False
        expected = _sign_desktop_sid(parts[1], owner_hash)
        return hmac.compare_digest(parts[2], expected)

    def _check_desktop_csrf(request: Request) -> str | None:
        if request.method.upper() in ("GET", "HEAD", "OPTIONS"):
            return None
        sec_fetch = (request.headers.get("sec-fetch-site") or "").strip().lower()
        if sec_fetch and sec_fetch not in ("same-origin", "none"):
            return "Cross-site request blocked for local desktop session."
        origin = (request.headers.get("origin") or "").strip()
        if origin:
            try:
                parsed_origin = urlsplit(origin)
            except ValueError:
                return "Invalid Origin header for local desktop session."
            orig_host = (parsed_origin.hostname or "").strip().lower()
            if orig_host not in _LOOPBACK_HOST_NAMES:
                return "Cross-origin request blocked for local desktop session."
            req_host = (request.headers.get("host") or "").strip().lower()
            if req_host and parsed_origin.netloc.lower() != req_host:
                return "Origin host/port mismatch for local desktop session."
        return None

    def _resolve_desktop_for_request(request: Request) -> tuple[dict | None, str | None]:
        """Resolve an HttpOnly local desktop session cookie when running native desktop_mode."""
        if not _desktop_loopback_eligible(request):
            return None, None
        raw_auth = request.headers.get("authorization") or ""
        bearer = raw_auth.split(" ", 1)[1].strip() if raw_auth.lower().startswith("bearer ") else ""
        if bearer and company.identity_for_token(bearer):
            return None, None
        cookie_tok = (request.cookies.get(DESKTOP_COOKIE_NAME) or "").strip()
        if not _verify_desktop_cookie(cookie_tok):
            return None, None
        csrf_err = _check_desktop_csrf(request)
        if csrf_err:
            return None, csrf_err
        return (
            {
                "principal_id": company.ceo,
                "kind": "owner",
                "scopes": ["*"],
                "access_level": "admin",
                "auth_provider": "local-desktop",
            },
            None,
        )

    def _attach_desktop_cookie_if_eligible(request: Request, resp: HTMLResponse) -> HTMLResponse:
        if not _desktop_loopback_eligible(request):
            return resp
        resp.headers["Cache-Control"] = "no-store"
        existing = (request.cookies.get(DESKTOP_COOKIE_NAME) or "").strip()
        if not _verify_desktop_cookie(existing):
            tok = _mint_desktop_cookie()
            if tok:
                resp.set_cookie(
                    key=DESKTOP_COOKIE_NAME,
                    value=tok,
                    path="/",
                    httponly=True,
                    samesite="strict",
                    secure=False,
                )
        return resp

    def principal(authorization: str | None = Header(default=None)):
        if authorization and authorization.lower().startswith("bearer "):
            raw_tok = authorization.split(" ", 1)[1].strip()
            if raw_tok:
                ident = company.identity_for_token(raw_tok)
                if ident:
                    return ident
        fstech_ident = _current_fstech_ident.get()
        if fstech_ident:
            return fstech_ident
        desktop_ident = _current_desktop_ident.get()
        if desktop_ident:
            return desktop_ident
        denied_reason = _current_fstech_denied.get()
        if denied_reason:
            raise HTTPException(status_code=403, detail=denied_reason)
        raise HTTPException(status_code=401, detail="unauthenticated")

    def scoped(ident, scope):
        try:
            company.require_scope(ident, scope)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    def scoped_any(ident, *scopes):
        for scope in scopes:
            try:
                company.require_scope(ident, scope)
                return
            except PermissionError:
                continue
        raise HTTPException(status_code=403, detail="Missing scope")

    def envelope(ident, body: Command):
        if body.expected_policy_version is not None and body.expected_policy_version != company.policy()["version"]:
            raise HTTPException(status_code=409, detail="Stale policy version")
        payload = dict(body.payload or {})
        payload.pop("actor", None)
        return payload

    def run(ident, key: str | None, payload: dict, handler):
        req_hash = digest({"payload": payload})

        def execute():
            from company.ota import OtaAuthRequiredError, OtaIntegrityError
            from company.recruiting import ProviderGenerationError
            try:
                result, code = handler()
            except OtaAuthRequiredError as exc:
                raise HTTPException(status_code=401, detail=str(exc)) from exc
            except OtaIntegrityError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            except PermissionError as exc:
                raise HTTPException(status_code=403, detail=str(exc)) from exc
            except NotImplementedError as exc:
                raise HTTPException(status_code=501, detail=str(exc)) from exc
            except LookupError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            except ProviderGenerationError as exc:
                raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
            except httpx.HTTPStatusError as exc:
                code = exc.response.status_code if exc.response is not None else 502
                status_out = 429 if code == 429 else 502
                raise HTTPException(status_code=status_out, detail=str(exc)) from exc
            except httpx.HTTPError as exc:
                raise HTTPException(status_code=502, detail=f"Upstream AI provider error: {exc}") from exc
            except ValueError as exc:
                text = str(exc)
                if "Stale" in text or "stale" in text or "rebase" in text:
                    raise HTTPException(status_code=409, detail=text) from exc
                raise HTTPException(status_code=422, detail=text) from exc
            wrapped = {
                "operation_id": digest({"result": result, "principal": ident["principal_id"]})[:16],
                "resource_version": company.policy()["version"],
                "status": "ok" if code < 300 else "error",
                "event_correlation_id": wrapped_corr(result),
                "result": result,
            }
            return result, code, wrapped

        if key:
            def work():
                _result, code, wrapped = execute()
                return wrapped, code, json.dumps(wrapped)

            try:
                outcome = company.run_idempotent(
                    key, ident["principal_id"], req_hash, work)
            except ValueError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
            if outcome["replay"]:
                return _json(json.loads(outcome["response_body"]), outcome["status_code"])
            return _json(outcome["result"], outcome["status_code"])

        _result, code, wrapped = execute()
        return _json(wrapped, code)

    def wrapped_corr(result):
        if isinstance(result, dict):
            return result.get("id") or result.get("task_id") or result.get("event_correlation_id")
        return None

    @app.get("/", response_class=HTMLResponse)
    def desk_page(request: Request):
        return _attach_desktop_cookie_if_eligible(request, HTMLResponse(DESK_HTML))

    @app.get("/desk", response_class=HTMLResponse)
    def desk_page_alias(request: Request):
        # fs-dev Caddy serves the companion at /; /desk keeps the CEO desk reachable on HTTPS.
        return _attach_desktop_cookie_if_eligible(request, HTMLResponse(DESK_HTML))

    @app.get("/welcome", response_class=HTMLResponse)
    def welcome():
        return WELCOME_HTML

    @app.get("/favicon.ico")
    def favicon():
        ico_path = ASSETS_DIR / "icons" / "favicon.ico"
        if ico_path.is_file():
            return Response(
                content=ico_path.read_bytes(),
                media_type="image/x-icon",
                headers={"Cache-Control": "public, max-age=86400"},
            )
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#3b82f6"/><stop offset="100%" stop-color="#34d399"/>'
            '</linearGradient></defs>'
            '<rect width="64" height="64" rx="14" fill="#0b1120"/>'
            '<rect x="6" y="6" width="52" height="52" rx="10" fill="none" stroke="url(#g)" stroke-width="3"/>'
            '<polygon points="32,14 48,24 48,40 32,50 16,40 16,24" fill="url(#g)" opacity="0.9"/>'
            '<circle cx="32" cy="32" r="5" fill="#0b1120"/>'
            '</svg>'
        )
        return Response(content=svg, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/apple-touch-icon.png")
    @app.get("/apple-touch-icon-precomposed.png")
    def apple_touch_icon():
        icon_path = ASSETS_DIR / "icons" / "apple-touch-icon.png"
        if not icon_path.is_file():
            raise HTTPException(status_code=404, detail="Icon not found")
        return Response(
            content=icon_path.read_bytes(),
            media_type="image/png",
            headers={"Cache-Control": "public, max-age=86400"},
        )

    @app.get("/desk-manifest.webmanifest")
    def desk_manifest():
        manifest = {
            "id": "/desk",
            "name": "FS-Corporation — CEO Desk",
            "short_name": "FS-Corporation",
            "description": "Persistent AI company command center, 3D HQ floorplan, and AI Recruiting Office.",
            "start_url": "/desk",
            "scope": "/",
            "display": "standalone",
            "orientation": "any",
            "background_color": "#0d0e11",
            "theme_color": "#0d0e11",
            "icons": [
                {
                    "src": "/static/icons/icon-192.png",
                    "sizes": "192x192",
                    "type": "image/png",
                    "purpose": "any",
                },
                {
                    "src": "/static/icons/icon-512.png",
                    "sizes": "512x512",
                    "type": "image/png",
                    "purpose": "any",
                },
                {
                    "src": "/static/icons/icon-512.png",
                    "sizes": "512x512",
                    "type": "image/png",
                    "purpose": "maskable",
                },
                {
                    "src": "/apple-touch-icon.png",
                    "sizes": "180x180",
                    "type": "image/png",
                    "purpose": "any",
                },
            ],
        }
        return Response(
            content=json.dumps(manifest),
            media_type="application/manifest+json",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    @app.get("/api/v1/health")
    def health():
        return {"ok": True, "version": app.version, "db": company.db_path}

    def _is_secure_request(request: Request) -> bool:
        proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").lower()
        return "https" in proto

    def _format_session_dict(ident: dict) -> dict:
        raw = ident.get("scopes")
        if raw is None:
            scopes = []
        elif isinstance(raw, str):
            scopes = json.loads(raw)
        else:
            scopes = list(raw)
        principal_id = ident["principal_id"]
        access_level = ident.get("access_level")
        if access_level is None and principal_id.startswith("companion-"):
            access_level = principal_id[len("companion-"):].rsplit("-", 1)[0]
        return {
            "principal_id": principal_id,
            "kind": ident["kind"],
            "access_level": access_level,
            "scopes": scopes,
            "auth_provider": ident.get("auth_provider") or "local",
            "fstech_user": ident.get("fstech_user"),
        }

    @app.get("/api/v1/auth/mode")
    def auth_mode(request: Request, authorization: str | None = Header(default=None)):
        ident = None
        if authorization and authorization.lower().startswith("bearer "):
            raw_tok = authorization.split(" ", 1)[1].strip()
            if raw_tok:
                ident = company.identity_for_token(raw_tok)
        if ident is None:
            ident = _current_fstech_ident.get()
        if ident is None:
            ident = _current_desktop_ident.get()
        if ident is not None:
            sess = _format_session_dict(ident)
            return {
                "fstech_auth_enabled": fstech_client.enabled,
                "fstech_public_url": fstech_client.public_url,
                "desktop_mode": desktop_session_enabled,
                "authenticated": True,
                "auth_provider": sess["auth_provider"],
                "principal_id": sess["principal_id"],
                "access_level": sess["access_level"],
                "scopes": sess["scopes"],
                "user": sess["fstech_user"],
            }
        return {
            "fstech_auth_enabled": fstech_client.enabled,
            "fstech_public_url": fstech_client.public_url,
            "desktop_mode": desktop_session_enabled,
            "authenticated": False,
            "auth_provider": None,
            "denied_reason": _current_fstech_denied.get(),
        }

    @app.post("/api/v1/auth/fstech-login")
    def fstech_login(request: Request, body: FsTechLoginBody):
        try:
            session_token, ident = fstech_client.login(
                body.identifier, body.password, ceo_actor=company.ceo
            )
        except FsTechAuthUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except FsTechCredentialsError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc
        except FsTechAccessDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

        sess = _format_session_dict(ident)
        resp = JSONResponse(
            status_code=200,
            content={
                "ok": True,
                "auth_provider": "fs-tech.io",
                "principal_id": sess["principal_id"],
                "access_level": sess["access_level"],
                "scopes": sess["scopes"],
                "user": sess["fstech_user"],
            },
        )
        resp.set_cookie(
            key=FSTECH_COOKIE_NAME,
            value=session_token,
            max_age=30 * 86400,
            path="/",
            httponly=True,
            samesite="lax",
            secure=_is_secure_request(request),
        )
        return resp

    @app.post("/api/v1/auth/fstech-logout")
    def fstech_logout(request: Request):
        cookie_tok = (request.cookies.get(FSTECH_COOKIE_NAME) or "").strip()
        if cookie_tok:
            fstech_client.invalidate(cookie_tok)
        resp = JSONResponse(status_code=200, content={"ok": True})
        resp.delete_cookie(key=FSTECH_COOKIE_NAME, path="/")
        return resp

    @app.get("/api/v1/session")
    def session(authorization: str | None = Header(default=None)):
        """Scopes for the presented token or fs-tech.io session, so a client never has to guess them.

        Deliberately requires authentication only: a read-only device must be
        able to learn that it is read-only.
        """
        ident = principal(authorization)
        result = _format_session_dict(ident)
        try:
            company.require_scope(ident, "organization.read")
            company._hr_or_ceo(ident["principal_id"])
            result["can_read_development"] = True
        except PermissionError:
            result["can_read_development"] = False
        return result

    @app.get("/api/v1/company")
    def get_company(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.status() | {"paused": company.db.execute("SELECT value FROM settings WHERE key='paused'").fetchone()[0]}

    @app.get("/api/v1/settings")
    def settings(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.list_company_settings()

    @app.patch("/api/v1/settings")
    def patch_settings(
            body: Command, authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        unknown = payload.keys() - {"updates"}
        if unknown:
            raise HTTPException(
                status_code=422, detail=f"Unknown fields: {sorted(unknown)}")
        return run(
            ident, idempotency_key, payload,
            lambda: (
                company.patch_company_settings(
                    ident["principal_id"], payload.get("updates")), 200),
        )

    @app.post("/api/v1/settings/reset")
    def reset_settings(
            body: Command, authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        unknown = payload.keys() - {"keys", "all_overlay"}
        if unknown:
            raise HTTPException(
                status_code=422, detail=f"Unknown fields: {sorted(unknown)}")
        return run(
            ident, idempotency_key, payload,
            lambda: (
                company.reset_company_settings(
                    ident["principal_id"],
                    keys=payload.get("keys"),
                    all_overlay=payload.get("all_overlay", False),
                ),
                200,
            ),
        )

    @app.get("/api/v1/settings/secrets-status")
    def settings_secrets_status(
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.secrets_status()

    @app.get("/api/v1/meetings")
    def meeting_history(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return {"items": meetings.recent(company)}

    @app.post("/api/v1/meetings/{action}")
    def meeting_command(action: str, body: Command, authorization: str | None = Header(default=None),
                        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        if not idempotency_key:
            raise HTTPException(status_code=422, detail="Idempotency-Key required")
        actor = ident["principal_id"]
        return run(ident, idempotency_key, {"meeting": action, "principal": actor, "body": payload},
                   lambda: (meetings.command(company, actor, action, payload), 200))

    @app.post("/api/v1/meetings/decisions/{decision_id}/decide")
    def meeting_decision_decide(
        decision_id: str,
        body: Command,
        authorization: str | None = Header(default=None),
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        actor = ident["principal_id"]
        return run(
            ident,
            idempotency_key,
            {"meeting_decision": decision_id, **payload},
            lambda: (
                meetings.decide_meeting_decision(
                    company,
                    actor,
                    decision_id,
                    str(payload.get("decision") or "approved"),
                    plan_override=payload.get("plan") if isinstance(payload.get("plan"), dict) else None,
                    reason=str(payload.get("reason") or ""),
                ),
                200,
            ),
        )

    def _require_local_drive_access(ident: dict):
        from company import local_drive

        scoped(ident, "project.enroll")
        if not local_drive.is_local_drive_browse_allowed(desktop_mode=desktop_session_enabled):
            raise HTTPException(
                status_code=403,
                detail="Local drive browsing is available only in the native local desktop app (or when FS_CORP_ALLOW_LOCAL_DRIVE_BROWSE=1).",
            )

    @app.get("/api/v1/local-drive/status")
    def local_drive_status(authorization: str | None = Header(default=None)):
        from company import local_drive

        ident = principal(authorization)
        scoped(ident, "company.read")
        allowed = local_drive.is_local_drive_browse_allowed(desktop_mode=desktop_session_enabled)
        return {
            "allowed": allowed,
            "desktop_mode": desktop_session_enabled,
            "browser_upload_supported": True,
            "registered": local_drive.list_registered_local_projects(company),
            "quick_roots": local_drive.quick_roots() if allowed else [],
        }

    @app.post("/api/v1/local-drive/upload-folder")
    def local_drive_upload_folder(
        body: Command,
        authorization: str | None = Header(default=None),
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        from company import local_drive

        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        folder_name = str(payload.get("folder_name") or "local-project")
        files_list = payload.get("files") or []
        return run(
            ident,
            idempotency_key,
            {"local_drive_upload": folder_name, "count": len(files_list) if isinstance(files_list, list) else 0},
            lambda: (
                local_drive.save_uploaded_local_folder(
                    company, ident["principal_id"], folder_name, files_list
                ),
                200,
            ),
        )

    @app.get("/api/v1/local-drive/browse")
    def local_drive_browse(
        path: str | None = Query(default=None),
        show_hidden: bool = Query(default=False),
        authorization: str | None = Header(default=None),
    ):
        from company import local_drive

        ident = principal(authorization)
        _require_local_drive_access(ident)
        try:
            return local_drive.browse_directory(path, show_hidden=show_hidden)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/local-drive/inspect")
    def local_drive_inspect(
        path: str = Query(...),
        authorization: str | None = Header(default=None),
    ):
        from company import local_drive

        ident = principal(authorization)
        _require_local_drive_access(ident)
        try:
            return local_drive.inspect_local_folder(path)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/local-drive/native-pick")
    def local_drive_native_pick(
        body: Command,
        authorization: str | None = Header(default=None),
    ):
        from company import local_drive

        ident = principal(authorization)
        _require_local_drive_access(ident)
        payload = envelope(ident, body)
        try:
            return local_drive.native_pick_folder(payload.get("initial_dir"))
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/local-drive/register")
    def local_drive_register(
        body: Command,
        authorization: str | None = Header(default=None),
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        from company import local_drive

        ident = principal(authorization)
        _require_local_drive_access(ident)
        payload = envelope(ident, body)
        return run(
            ident,
            idempotency_key,
            {"local_drive_register": True, **payload},
            lambda: (
                local_drive.register_local_project(
                    company, ident["principal_id"], str(payload.get("path") or "")
                ),
                200,
            ),
        )

    @app.get("/api/v1/github-pat/status")
    def github_pat_status_route(
        probe: bool = Query(default=True),
        authorization: str | None = Header(default=None),
    ):
        from company import github_pat

        ident = principal(authorization)
        scoped(ident, "company.read")
        return github_pat.github_pat_status(company.data_dir, probe_live=probe)

    @app.get("/api/v1/github-pat/repos")
    def github_pat_repos_route(
        q: str = Query(default=""),
        visibility: str = Query(default="all"),
        per_page: int = Query(default=80),
        authorization: str | None = Header(default=None),
    ):
        from company import github_pat

        ident = principal(authorization)
        scoped(ident, "company.read")
        try:
            return github_pat.list_pat_repos(
                query=q, visibility=visibility, per_page=per_page, data_dir=company.data_dir
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/github-pat/inspect")
    def github_pat_inspect_route(
        repo: str = Query(...),
        ref: str | None = Query(default=None),
        authorization: str | None = Header(default=None),
    ):
        from company import github_pat

        ident = principal(authorization)
        scoped(ident, "company.read")
        try:
            return github_pat.inspect_pat_repo(repo, ref=ref, data_dir=company.data_dir)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/github-pat/connect")
    def github_pat_connect_route(
        body: Command,
        authorization: str | None = Header(default=None),
    ):
        from company import github_pat

        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        try:
            return github_pat.connect_github_pat(
                company, ident["principal_id"], str(payload.get("token") or "")
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.delete("/api/v1/github-pat/connect")
    def github_pat_disconnect_route(
        authorization: str | None = Header(default=None),
    ):
        from company import github_pat

        ident = principal(authorization)
        scoped(ident, "project.enroll")
        try:
            return github_pat.disconnect_github_pat(company, ident["principal_id"])
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    # --- Over-The-Air (OTA) Software Updates (ADR-091) ---

    @app.get("/api/v1/ota/status")
    def ota_status_route(authorization: str | None = Header(default=None)):
        from company import ota

        ident = principal(authorization)
        scoped(ident, "company.read")
        return ota.get_ota_status(company, desktop_mode=desktop_mode)

    @app.post("/api/v1/ota/check")
    def ota_check_route(
        body: Command,
        authorization: str | None = Header(default=None),
    ):
        from company import ota

        ident = principal(authorization)
        scoped(ident, "company.read")
        payload = envelope(ident, body)
        try:
            return ota.check_for_updates(
                company,
                desktop_mode=desktop_mode,
                manifest_url=payload.get("manifest_url"),
                channel=payload.get("channel"),
                actor=ident["principal_id"],
            )
        except ota.OtaError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/ota/auth/device/start")
    def ota_auth_device_start_route(
        body: Command,
        authorization: str | None = Header(default=None),
    ):
        from company import ota

        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        try:
            return ota.start_device_auth(
                company,
                desktop_mode=desktop_mode,
                manifest_url=payload.get("manifest_url"),
            )
        except ota.OtaNotAllowedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ota.OtaError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/ota/auth/device/poll")
    def ota_auth_device_poll_route(
        body: Command,
        authorization: str | None = Header(default=None),
    ):
        from company import ota

        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        try:
            return ota.poll_device_auth(
                company,
                str(payload.get("device_code") or ""),
                desktop_mode=desktop_mode,
                manifest_url=payload.get("manifest_url"),
            )
        except ota.OtaNotAllowedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ota.OtaError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/ota/auth/login")
    def ota_auth_login_route(
        body: Command,
        authorization: str | None = Header(default=None),
    ):
        from company import ota

        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        try:
            return ota.login_ota_account(
                company,
                str(payload.get("identifier") or ""),
                str(payload.get("password") or ""),
                desktop_mode=desktop_mode,
                manifest_url=payload.get("manifest_url"),
            )
        except ota.OtaAuthRequiredError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc
        except ota.OtaNotAllowedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ota.OtaError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.delete("/api/v1/ota/auth")
    def ota_auth_disconnect_route(authorization: str | None = Header(default=None)):
        from company import ota

        ident = principal(authorization)
        scoped(ident, "company.pause")
        return ota.disconnect_ota_account(company.data_dir)

    @app.post("/api/v1/ota/download")
    def ota_download_route(
        body: Command,
        authorization: str | None = Header(default=None),
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        from company import ota

        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(
            ident,
            idempotency_key,
            payload | {"action": "ota.download"},
            lambda: (
                ota.download_update(
                    company,
                    desktop_mode=desktop_mode,
                    artifact_id=payload.get("artifact_id"),
                    manifest_url=payload.get("manifest_url"),
                    channel=payload.get("channel"),
                    actor=ident["principal_id"],
                ),
                200,
            ),
        )

    @app.post("/api/v1/ota/apply")
    def ota_apply_route(
        body: Command,
        authorization: str | None = Header(default=None),
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        from company import ota

        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(
            ident,
            idempotency_key,
            payload | {"action": "ota.apply"},
            lambda: (
                ota.apply_update(
                    company,
                    desktop_mode=desktop_mode,
                    artifact_id=payload.get("artifact_id"),
                    dry_run=bool(payload.get("dry_run", False)),
                    actor=ident["principal_id"],
                ),
                200,
            ),
        )

    @app.post("/api/v1/github-pat/pull")
    def github_pat_pull_route(
        body: Command,
        authorization: str | None = Header(default=None),
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        from company import github_pat

        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        return run(
            ident,
            idempotency_key,
            {"github_pat_pull": True, **payload},
            lambda: (
                github_pat.pull_pat_repo_to_local(
                    company,
                    ident["principal_id"],
                    str(payload.get("repo") or ""),
                    branch=payload.get("branch"),
                ),
                200,
            ),
        )

    @app.get("/api/v1/activity")
    def activity(status: str = "open",
                 authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        try:
            return company.list_activity(status)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/scorecard")
    def scorecard(period_start: str | None = None, period_end: str | None = None,
                  authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        try:
            return company.compute_scorecard(period_start, period_end)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/model-profiles")
    def model_profiles(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        from company.model_provider import ALL_PROVIDERS, PROVIDER_PRESETS, THINKING_LEVELS
        return {
            "profiles": company.list_model_profiles(),
            "active_keys": company.active_api_keys(),
            "presets": PROVIDER_PRESETS,
            "providers": sorted(ALL_PROVIDERS),
            "thinking_levels": list(THINKING_LEVELS),
            "capabilities_catalog": [
                "text", "code_review", "code_generation", "reasoning",
                "tool_use", "vision", "planning", "image_generation",
            ],
            "data_classifications": ["public", "internal", "restricted"],
        }

    @app.post("/api/v1/model-profiles")
    def upsert_model_profile_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "model.assign")
        payload = envelope(ident, body)
        profile_id = payload.get("id") or payload.get("profile_id")
        return run(
            ident,
            idempotency_key,
            payload,
            lambda: ({"profile": company.upsert_model_profile(ident["principal_id"], profile_id, payload)}, 200),
        )

    @app.put("/api/v1/model-profiles/{profile_id}")
    def put_model_profile_route(
            profile_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "model.assign")
        payload = envelope(ident, body)
        return run(
            ident,
            idempotency_key,
            {"profile_id": profile_id, **payload},
            lambda: ({"profile": company.upsert_model_profile(ident["principal_id"], profile_id, payload)}, 200),
        )

    @app.post("/api/v1/model-profiles/{profile_id}/toggle")
    def toggle_model_profile_route(
            profile_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "model.assign")
        payload = envelope(ident, body)
        if "enabled" not in payload or not isinstance(payload["enabled"], bool):
            raise HTTPException(status_code=422, detail="enabled boolean required")
        return run(
            ident,
            idempotency_key,
            {"profile_id": profile_id, "enabled": payload["enabled"]},
            lambda: ({"profile": company.set_model_profile_enabled(ident["principal_id"], profile_id, payload["enabled"])}, 200),
        )

    @app.post("/api/v1/model-profiles/{profile_id}/thinking")
    def set_model_profile_thinking_route(
            profile_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "model.assign")
        payload = envelope(ident, body)
        if "thinking_level" not in payload:
            raise HTTPException(status_code=422, detail="thinking_level required")
        return run(
            ident,
            idempotency_key,
            {"profile_id": profile_id, "thinking_level": payload["thinking_level"]},
            lambda: ({"profile": company.set_model_profile_thinking(ident["principal_id"], profile_id, payload["thinking_level"])}, 200),
        )

    @app.post("/api/v1/model-profiles/{profile_id}/spend-limit")
    def set_model_profile_spend_limit_route(
            profile_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "model.assign")
        payload = envelope(ident, body)
        return run(
            ident,
            idempotency_key,
            {"profile_id": profile_id, **payload},
            lambda: ({
                "profile": company.set_model_profile_spend_limit(
                    ident["principal_id"],
                    profile_id,
                    spend_limit_cents=payload.get("spend_limit_cents"),
                    spend_limit_usd=payload.get("spend_limit_usd"),
                )
            }, 200),
        )

    @app.get("/api/v1/model-usage")
    def model_usage_route(
            limit: int = Query(default=25, ge=1, le=200),
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.token_usage_summary(limit=limit)

    @app.delete("/api/v1/model-profiles/{profile_id}")
    def delete_model_profile_route(
            profile_id: str,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "model.assign")
        return run(
            ident,
            idempotency_key,
            {"delete_profile_id": profile_id},
            lambda: (company.delete_model_profile(ident["principal_id"], profile_id), 200),
        )

    @app.post("/api/v1/model-profiles/{profile_id}/probe")
    def probe_model_profile_route(
            profile_id: str,
            body: Command,
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        payload = envelope(ident, body)
        try:
            return company.probe_model_profile(profile_id, live=bool(payload.get("live", False)))
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/model-profiles/seed-defaults")
    def seed_model_profiles_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "model.assign")
        payload = envelope(ident, body)
        return run(
            ident,
            idempotency_key,
            {"seed_defaults": True, **payload},
            lambda: (company.seed_default_models(ident["principal_id"]), 200),
        )

    @app.post("/api/v1/model-profiles/repair-retired")
    def repair_retired_model_profiles_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "model.assign")
        payload = envelope(ident, body)
        return run(
            ident,
            idempotency_key,
            {"repair_retired": True, **payload},
            lambda: (company.repair_retired_model_profiles(
                ident["principal_id"], live=bool(payload.get("live", True))
            ), 200),
        )

    @app.get("/api/v1/model-assignments")
    def list_model_assignments_route(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.list_model_assignments()

    @app.delete("/api/v1/model-assignments/{scope_kind}/{scope_id}")
    def clear_model_assignment_route(
            scope_kind: str,
            scope_id: str,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "model.assign")
        return run(
            ident,
            idempotency_key,
            {"clear": True, "scope_kind": scope_kind, "scope_id": scope_id},
            lambda: (company.unassign_model(ident["principal_id"], scope_kind, scope_id), 200),
        )

    @app.get("/api/v1/model-routing/resolve")
    def resolve_model_routing_route(
            department_id: str | None = None,
            position_id: str | None = None,
            employee_id: str | None = None,
            task_id: str | None = None,
            capability: str = "text",
            classification: str = "public",
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        try:
            return company.resolve_role_model(
                department_id=department_id,
                position_id=position_id,
                employee_id=employee_id,
                task_id=task_id,
                capability=capability,
                classification=classification,
            )
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/model-routing/auto-assign")
    def auto_assign_model_routing_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "model.assign")
        payload = envelope(ident, body)
        unknown = payload.keys() - {"overwrite_existing"}
        if unknown:
            raise HTTPException(status_code=422, detail=f"Unknown fields: {sorted(unknown)}")
        return run(
            ident,
            idempotency_key,
            payload | {"auto_assign": True},
            lambda: (
                company.auto_assign_from_active_keys(
                    ident["principal_id"],
                    overwrite_existing=bool(payload.get("overwrite_existing", False)),
                ),
                200,
            ),
        )

    @app.get("/api/v1/benchmarks")
    def benchmarks(role: str | None = None, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return {"items": company.list_benchmark_results(role=role)}

    @app.get("/api/v1/objectives")
    def objectives(status: str | None = None,
                   authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        try:
            return company.list_objectives(status)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/objectives")
    def create_objective(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        return run(
            ident, idempotency_key, payload,
            lambda: (
                company.set_objective(ident["principal_id"], **payload), 200))

    @app.post("/api/v1/objectives/{objective_id}/close")
    def close_objective(
            objective_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        if payload:
            raise HTTPException(
                status_code=422, detail=f"Unknown fields: {sorted(payload)}")
        return run(
            ident, idempotency_key, {"objective_id": objective_id},
            lambda: (
                company.close_objective(ident["principal_id"], objective_id), 200))

    @app.post("/api/v1/company/pause")
    def pause(body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (company.pause(ident["principal_id"]) or {"paused": True}, 200))

    @app.post("/api/v1/company/resume")
    def resume(body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.resume")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (company.pause(ident["principal_id"], False) or {"paused": False}, 200))

    @app.get("/api/v1/company/api-connection")
    def company_api_connection(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        from company.auto_bootstrap import api_connection_status
        return api_connection_status(company)

    @app.post("/api/v1/company/auto-generate-workforce")
    def auto_generate_workforce_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        from company.auto_bootstrap import generate_full_workforce
        return run(
            ident,
            idempotency_key,
            payload,
            lambda: (
                generate_full_workforce(
                    company,
                    ident["principal_id"],
                    include_dormant=bool(payload.get("include_dormant", True)),
                ),
                200,
            ),
        )

    @app.post("/api/v1/company/auto-generate-workflow")
    def auto_generate_workflow_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        from company.auto_bootstrap import generate_full_workflow
        return run(
            ident,
            idempotency_key,
            payload,
            lambda: (
                generate_full_workflow(
                    company,
                    ident["principal_id"],
                    goal=str(payload.get("goal") or ""),
                    project_id=str(payload.get("project_id") or ""),
                    domain=str(payload.get("domain") or "software"),
                    platform=str(payload.get("platform") or "esp32"),
                    use_live_model=bool(payload.get("use_live_model", True)),
                    fulfill_locks=bool(payload.get("fulfill_locks", False)),
                ),
                200,
            ),
        )

    @app.post("/api/v1/ops/idempotency/prune")
    def idempotency_prune(
            body: Command, authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        unknown = payload.keys() - {"older_than_days"}
        if unknown:
            raise HTTPException(status_code=422, detail=f"Unknown fields: {sorted(unknown)}")
        return run(
            ident, idempotency_key, payload,
            lambda: (company.prune_idempotency_keys(
                ident["principal_id"], payload.get("older_than_days")), 200),
        )

    @app.get("/api/v1/departments")
    def departments(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        rows = [dict(r) for r in company.db.execute("SELECT id,name,head_title,initially_active FROM departments ORDER BY id")]
        return {"departments": rows}

    @app.get("/api/v1/industry-packs")
    def industry_packs(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        return company.list_industry_packs()

    @app.get("/api/v1/divisions")
    def divisions(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        return company.list_divisions()

    @app.post("/api/v1/divisions/proposals")
    def propose_division(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        return run(
            ident, idempotency_key, payload,
            lambda: (
                company.propose_division(ident["principal_id"], **payload), 200))

    @app.post("/api/v1/divisions/{division_id}/activate")
    def activate_division(
            division_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        if payload:
            raise HTTPException(
                status_code=422, detail=f"Unknown fields: {sorted(payload)}")
        return run(
            ident, idempotency_key, {"division_id": division_id},
            lambda: (
                company.activate_division(ident["principal_id"], division_id), 200))

    @app.post("/api/v1/divisions/{division_id}/deactivate")
    def deactivate_division(
            division_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        if payload:
            raise HTTPException(
                status_code=422, detail=f"Unknown fields: {sorted(payload)}")
        return run(
            ident, idempotency_key, {"division_id": division_id},
            lambda: (
                company.deactivate_division(ident["principal_id"], division_id), 200))

    @app.get("/api/v1/org")
    def org(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        return company.list_org()

    @app.get("/api/v1/metrics/office")
    def office_metrics_route(
            period_days: int | None = 30,
            department_id: str | None = None,
            employee_id: str | None = None,
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        from .metrics import compute_office_metrics
        days = None if (period_days is not None and period_days <= 0) else period_days
        return compute_office_metrics(
            company,
            period_days=days,
            department_id=department_id or None,
            employee_id=employee_id or None,
        )

    @app.post("/api/v1/projects/wizard/preflight")
    def project_wizard_preflight_route(
            body: Command,
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        from .project_wizard import preflight_project_wizard
        try:
            return preflight_project_wizard(company, ident["principal_id"], payload)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/projects/wizard/launch")
    def project_wizard_launch_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        from .project_wizard import launch_project_wizard
        return run(
            ident,
            idempotency_key,
            {"wizard_launch": True, **payload},
            lambda: (launch_project_wizard(company, ident["principal_id"], payload), 200),
        )

    @app.get("/api/v1/inbox/head")
    def head_inbox(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        inbox = company.list_head_inbox(ident["principal_id"])
        candidates = set(company.policy()["grants"])
        candidates.update(r[0] for r in company.db.execute(
            "SELECT DISTINCT grantee FROM delegations WHERE status='active'"))
        for item in inbox["items"]:
            if item["status"] == "queued_for_head":
                item["options"] = [{"id": pid, "actions": actions} for pid in sorted(candidates)
                                   if (actions := company.task_actions(pid, item["project_id"]))]
        return inbox

    @app.get("/api/v1/cross-department-requests")
    def cross_department_requests(
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        return company.list_cross_dept_requests(ident["principal_id"])

    @app.post("/api/v1/cross-department-requests")
    def cross_department_request_create(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        return run(
            ident,
            idempotency_key,
            payload,
            lambda: (
                company.create_cross_dept_request(
                    ident["principal_id"], **payload),
                200,
            ),
        )

    @app.post("/api/v1/cross-department-requests/{request_id}/accept")
    def cross_department_request_accept(
            request_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        return run(
            ident,
            idempotency_key,
            payload | {"request_id": request_id},
            lambda: (
                company.accept_cross_dept_request(
                    ident["principal_id"], request_id),
                200,
            ),
        )

    @app.post("/api/v1/dispatches/{dispatch_id}/assign")
    def dispatch_assign(
            dispatch_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        command_payload = payload | {"dispatch_id": dispatch_id}
        return run(
            ident,
            idempotency_key,
            command_payload,
            lambda: (
                company.assign_dispatch(
                    ident["principal_id"],
                    dispatch_id,
                    payload["assignee"],
                    action=payload["action"],
                    cost_cents=payload["cost_cents"],
                ),
                200,
            ),
        )

    @app.post("/api/v1/org/heads")
    def org_heads(body: Command, authorization: str | None = Header(default=None),
                  idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)

        def go():
            if payload.get("vacate"):
                return company.vacate_head(
                    ident["principal_id"], payload["department_id"]), 200
            return company.appoint_head(
                ident["principal_id"], payload["department_id"], payload["principal_id"]), 200

        return run(ident, idempotency_key, payload, go)

    @app.post("/api/v1/org/assignments")
    def org_assignments(body: Command, authorization: str | None = Header(default=None),
                        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)

        def go():
            if payload.get("release"):
                return company.release_position(
                    ident["principal_id"], payload["assignment_id"]), 200
            return company.assign_position(
                ident["principal_id"], payload["position_id"], payload["principal_id"],
                payload.get("reports_to_seat_id")), 200

        return run(ident, idempotency_key, payload, go)

    @app.post("/api/v1/org/departments")
    def org_departments_create(body: Command, authorization: str | None = Header(default=None),
                               idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (
            company.create_department(
                ident["principal_id"],
                department_id=payload.get("id") or payload.get("department_id"),
                name=payload["name"],
                head_title=payload["head_title"],
                mission=payload["mission"],
                measures=payload.get("measures") or [],
                room_type=payload["room_type"],
                initially_active=bool(payload.get("initially_active", False)),
                default_model_profile=payload.get("default_model_profile", "mock-text"),
                parent_department_id=payload.get("parent_department_id"),
                display_order=payload.get("display_order"),
                context=payload.get("context"),
                rules=payload.get("rules"),
                goals=payload.get("goals"),
                chain_of_command=payload.get("chain_of_command"),
                accent_color=payload.get("accent_color"),
                starter_positions=payload.get("starter_positions"),
                auto_place_room=bool(payload.get("auto_place_room", False)),
            ), 200))

    @app.patch("/api/v1/org/departments/{department_id}")
    def org_departments_update(department_id: str, body: Command,
                               authorization: str | None = Header(default=None),
                               idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        reason = payload.pop("reason", "update")
        payload.pop("id", None)
        payload.pop("department_id", None)
        return run(ident, idempotency_key, payload | {"department_id": department_id}, lambda: (
            company.update_department(
                ident["principal_id"], department_id, reason=reason, **payload), 200))

    @app.post("/api/v1/org/departments/{department_id}/retire")
    def org_departments_retire(department_id: str, body: Command,
                               authorization: str | None = Header(default=None),
                               idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"department_id": department_id}, lambda: (
            company.retire_department(ident["principal_id"], department_id), 200))

    @app.post("/api/v1/org/departments/reorder")
    def org_departments_reorder(body: Command, authorization: str | None = Header(default=None),
                                idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (
            company.reorder_departments(ident["principal_id"], payload["items"]), 200))

    @app.post("/api/v1/org/architect/chat")
    def org_architect_chat_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        from company.org_architect import architect_chat
        return run(
            ident,
            idempotency_key,
            {"action": "org.architect.chat", **payload},
            lambda: (
                architect_chat(
                    company,
                    ident["principal_id"],
                    messages=payload.get("messages"),
                    message=payload.get("message"),
                    current_draft=payload.get("current_draft"),
                    mode=str(payload.get("mode") or "full"),
                    desired_employee_count=int(
                        payload.get("desired_employee_count")
                        if payload.get("desired_employee_count") is not None
                        else 3
                    ),
                    profile_id=payload.get("profile_id") or None,
                ),
                200,
            ),
        )

    @app.post("/api/v1/org/architect/apply")
    def org_architect_apply_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        from company.org_architect import apply_architect_plan
        return run(
            ident,
            idempotency_key,
            {"action": "org.architect.apply", **payload},
            lambda: (
                apply_architect_plan(
                    company,
                    ident["principal_id"],
                    department_draft=payload.get("department_draft"),
                    department_action=str(payload.get("department_action") or "auto"),
                    room_spec=payload.get("room_spec"),
                    place_room=bool(payload.get("place_room", False)),
                    employees=payload.get("employees"),
                    auto_hire=bool(payload.get("auto_hire", True)),
                ),
                200,
            ),
        )

    @app.post("/api/v1/org/positions")
    def org_positions_create(body: Command, authorization: str | None = Header(default=None),
                             idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (
            company.create_position(
                ident["principal_id"],
                department_id=payload["department_id"],
                title=payload["title"],
                display_order=payload.get("display_order"),
            ), 200))

    @app.patch("/api/v1/org/positions/{position_id:path}")
    def org_positions_update(position_id: str, body: Command,
                             authorization: str | None = Header(default=None),
                             idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        fields = {k: payload[k] for k in ("title", "display_order", "status") if k in payload}
        return run(ident, idempotency_key, payload | {"position_id": position_id}, lambda: (
            company.update_position(ident["principal_id"], position_id, **fields), 200))

    @app.post("/api/v1/projects/{project_id}/departments/{department_id}/activate")
    def activate_project_department(
            project_id: str, department_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        command_payload = payload | {
            "project_id": project_id,
            "department_id": department_id,
        }
        return run(
            ident,
            idempotency_key,
            command_payload,
            lambda: (company.activate_department_for_project(
                ident["principal_id"], project_id, department_id), 200),
        )

    @app.post("/api/v1/delegations")
    def delegations(body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "delegation.propose")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: ({"id": company.create_delegation(ident["principal_id"], **payload)}, 200))

    @app.post("/api/v1/delegations/{did}/revoke")
    def revoke(did: str, body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "delegation.revoke")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"id": did}, lambda: (company.revoke_delegation(ident["principal_id"], did) or {"id": did, "status": "revoked"}, 200))

    @app.post("/api/v1/policy-proposals")
    def propose(body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "policy.propose")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: ({"id": company.propose_policy(ident["principal_id"], payload["policy"], payload.get("reason", "api"))}, 200))

    @app.post("/api/v1/policy-proposals/{pid}/decision")
    def policy_decision(pid: str, body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "policy.approve")
        payload = envelope(ident, body)
        decision = payload.get("decision", "approved")
        def go():
            if decision == "approved":
                company.approve_policy(ident["principal_id"], pid)
            elif decision == "rejected":
                company.reject_policy(ident["principal_id"], pid, payload.get("reason", "rejected"))
            elif decision == "withdrawn":
                company.withdraw_policy(ident["principal_id"], pid)
            else:
                raise ValueError("Unknown decision")
            return {"id": pid, "decision": decision}, 200
        return run(ident, idempotency_key, payload | {"id": pid}, go)

    @app.get("/api/v1/policy-proposals/{pid}/diff")
    def policy_diff(pid: str, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "policy.propose")
        try:
            return company.policy_diff(pid)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/policy/rollback")
    def rollback(body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "policy.approve")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: ({"version": company.rollback_policy(ident["principal_id"], payload["target_version"], payload.get("reason", "rollback"))}, 200))

    @app.get("/api/v1/governance")
    def governance_route(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.governance_summary()

    @app.get("/api/v1/dashboard")
    def dashboard(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.ceo_dashboard()

    @app.get("/api/v1/projects")
    def list_projects(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return {"projects": company.list_projects()}

    def repository_owner(request, authorization):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        if ident["kind"] != "owner" or ident["principal_id"] != company.ceo:
            raise HTTPException(403, "Human owner required")
        username = None
        if ident.get("auth_provider") == "fs-tech.io":
            username = (ident.get("fstech_user") or {}).get("username", "")
        elif "x-fstech-demo-role" in request.headers or "x-fstech-demo-user" in request.headers:
            if request.headers.get("x-fstech-demo-role") != "admin":
                raise HTTPException(403, "Human owner required")
            username = request.headers.get("x-fstech-demo-user", "")
        if username is not None and (not username or username != os.getenv("FS_CORP_REVIEW_OWNER")):
            raise HTTPException(403, "Only the configured owner may access repository work")
        return ident

    @app.get("/api/v1/repository-work")
    def repository_work_read(request: Request, rid: str | None = None, name: str | None = None,
                             github: bool = False, github_pat_list: bool = Query(default=False, alias="github_pat"),
                             authorization: str | None = Header(default=None)):
        repository_owner(request, authorization)
        from company import github_pat, local_drive, repository_work as work, repo_gateway
        from company.local_repos import local_repos_root
        try:
            if github:
                data = {"repositories": work.installations()}
            elif github_pat_list:
                res = github_pat.list_pat_repos(data_dir=company.data_dir)
                data = {
                    "repositories": [
                        {"id": r["full_name"], "name": f"{r['full_name']}{' (Private)' if r['private'] else ''}"}
                        for r in res.get("repositories") or []
                    ]
                }
            elif rid:
                data = work.detail(company, rid, name)
            else:
                from company.dispatch_recommend import BRIEF_TEMPLATES, CRITERIA_TEMPLATES
                pat_tok, _ = github_pat.get_github_pat(company.data_dir)
                data = {
                    "items": work.latest(company),
                    "root": str(local_repos_root()),
                    "briefs": BRIEF_TEMPLATES,
                    "criteria": CRITERIA_TEMPLATES,
                    "local": sorted(repo_gateway.local_sources()),
                    "registered_local": local_drive.list_registered_local_projects(company),
                    "local_drive_allowed": local_drive.is_local_drive_browse_allowed(desktop_mode=desktop_session_enabled),
                    "github_pat_configured": bool(pat_tok),
                }
            return JSONResponse(data, headers={"Cache-Control": "no-store"})
        except (ValueError, PermissionError, OSError, httpx.HTTPError, NotImplementedError) as exc:
            raise HTTPException(422, str(exc) if isinstance(exc, (ValueError, PermissionError))
                                else "Check GitHub access and repository storage") from exc

    @app.post("/api/v1/repository-work/{action}")
    def repository_work_command(action: str, body: Command, request: Request,
                                authorization: str | None = Header(default=None),
                                idempotency_key: str = Header(alias="Idempotency-Key")):
        from company import repository_work as work
        ident = repository_owner(request, authorization)
        payload = envelope(ident, body)
        if not idempotency_key.strip():
            raise HTTPException(422, "Idempotency key required")
        return run(ident, "repository:" + digest([ident["principal_id"], idempotency_key]),
                   {"repository_action": action, "payload": payload},
                   lambda: (work.command(company, ident["principal_id"], action, payload), 200))

    @app.get("/api/v1/local-repos")
    def local_repos(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.list_local_repos()

    @app.get("/api/v1/projects/locks")
    def list_all_project_locks_route(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        from company.job_unlock import list_all_locked_items
        return list_all_locked_items(company)

    @app.post("/api/v1/projects/fulfill-prompt")
    def fulfill_job_prompt_new_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        from company.job_unlock import fulfill_job_prompt
        return run(
            ident,
            idempotency_key,
            {"action": "projects.fulfill_prompt", **payload},
            lambda: (
                fulfill_job_prompt(
                    company,
                    ident["principal_id"],
                    prompt=str(payload.get("prompt") or payload.get("goal") or ""),
                    project_id=(str(payload.get("project_id") or "").strip() or None),
                    domain=(str(payload.get("domain") or "").strip() or None),
                    platform=(str(payload.get("platform") or "").strip() or None),
                    auto_resume=bool(payload.get("auto_resume", False)),
                    auto_accept=bool(payload.get("auto_accept", False)),
                    use_live_model=bool(payload.get("use_live_model", True)),
                ),
                200,
            ),
        )

    @app.get("/api/v1/projects/{project_id}")
    def get_project(project_id: str, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        try:
            detail = company.project_detail(project_id)
            detail["task_actions"] = company.task_actions(ident["principal_id"], project_id)
            return detail
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/projects/{project_id}/locks")
    def get_project_locks_route(project_id: str, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        from company.job_unlock import inspect_project_locks
        try:
            return inspect_project_locks(company, project_id)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/projects/{project_id}/locks/fix")
    def fix_project_lock_route(
            project_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        from company.job_unlock import fix_project_lock
        return run(
            ident,
            idempotency_key,
            {"action": "projects.fix_lock", "project_id": project_id, **payload},
            lambda: (
                fix_project_lock(
                    company,
                    ident["principal_id"],
                    project_id,
                    lock_id=str(payload.get("lock_id") or ""),
                    fix_action=str(payload.get("fix_action") or ""),
                    params=payload.get("params") if isinstance(payload.get("params"), dict) else payload,
                ),
                200,
            ),
        )

    @app.post("/api/v1/projects/{project_id}/fulfill-prompt")
    def fulfill_job_prompt_existing_route(
            project_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        from company.job_unlock import fulfill_job_prompt
        return run(
            ident,
            idempotency_key,
            {"action": "projects.fulfill_prompt", "project_id": project_id, **payload},
            lambda: (
                fulfill_job_prompt(
                    company,
                    ident["principal_id"],
                    prompt=str(payload.get("prompt") or payload.get("goal") or ""),
                    project_id=project_id,
                    auto_resume=bool(payload.get("auto_resume", False)),
                    auto_accept=bool(payload.get("auto_accept", False)),
                    use_live_model=bool(payload.get("use_live_model", True)),
                ),
                200,
            ),
        )

    @app.post("/api/v1/tasks/{task_id}/request-qc")
    def request_independent_qc_route(
            task_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        from company.job_unlock import run_independent_qc_inspection
        return run(
            ident,
            idempotency_key,
            {"action": "tasks.request_qc", "task_id": task_id, **payload},
            lambda: (
                run_independent_qc_inspection(
                    company,
                    ident["principal_id"],
                    task_id,
                    use_live_model=bool(payload.get("use_live_model", True)),
                ),
                200,
            ),
        )

    @app.post("/api/v1/learning/{assignment_id}/complete-and-certify")
    def complete_and_certify_learning_route(
            assignment_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        from company.job_unlock import complete_and_certify_learning
        return run(
            ident,
            idempotency_key,
            {"action": "learning.complete_and_certify", "assignment_id": assignment_id, **payload},
            lambda: (
                complete_and_certify_learning(
                    company,
                    ident["principal_id"],
                    assignment_id,
                    url=str(payload.get("url") or ""),
                    study_summary=str(payload.get("study_summary") or ""),
                    title=str(payload.get("title") or ""),
                ),
                200,
            ),
        )

    @app.post("/api/v1/employees/{employee_id}/certify-training")
    def certify_employee_training_route(
            employee_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        from company.job_unlock import complete_and_certify_learning
        def _do():
            company._hr_or_ceo(ident["principal_id"])
            due = company.training_due(employee_id)
            if due:
                company._assign_training(employee_id, ident["principal_id"])
            rows = company.db.execute(
                "SELECT id FROM learning_assignments WHERE learner=? AND status != 'acquired'",
                (employee_id,),
            ).fetchall()
            done = [
                complete_and_certify_learning(
                    company,
                    ident["principal_id"],
                    r["id"],
                    study_summary=str(payload.get("study_summary") or ""),
                )
                for r in rows
            ]
            return {"ok": True, "employee_id": employee_id, "certified": done, "certified_count": len(done)}, 200
        return run(ident, idempotency_key, {"action": "employee.certify_training", "employee_id": employee_id, **payload}, _do)

    @app.post("/api/v1/projects/{project_id}/run-queued")
    def run_project_queued_tasks(
        project_id: str,
        body: Command,
        authorization: str | None = Header(default=None),
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        from company.project_wizard import run_queued_project_tasks

        ident = principal(authorization)
        scoped(ident, "task.dispatch")
        payload = envelope(ident, body)
        return run(
            ident,
            idempotency_key,
            {"run_queued": project_id, **payload},
            lambda: (
                run_queued_project_tasks(
                    company,
                    ident["principal_id"],
                    project_id,
                    use_live_model=bool(payload.get("use_live_model", True)),
                    max_tasks=int(payload.get("max_tasks", 8)),
                ),
                200,
            ),
        )

    @app.get("/api/v1/decisions/inbox")
    def decisions_inbox(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.decisions_inbox()

    @app.get("/api/v1/owner-inbox")
    def owner_inbox(status: str | None = None, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        try:
            return company.owner_inbox(status)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/owner-inbox")
    def owner_inbox_create(body: Command, authorization: str | None = Header(default=None),
                            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "owner.escalate")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (company.create_owner_request(
            ident["principal_id"], payload["department_id"], payload["kind"],
            payload["subject"], payload["body"], payload.get("project_id")), 200))

    @app.get("/api/v1/push/subscriptions")
    def push_list(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        try:
            return {"subscriptions": company.list_push_subscriptions(ident["principal_id"])}
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @app.post("/api/v1/push/subscriptions")
    def push_register(body: Command, authorization: str | None = Header(default=None),
                      idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (
            company.register_push_subscription(ident["principal_id"], payload["endpoint"], payload.get("keys")), 200))

    @app.post("/api/v1/push/subscriptions/{subscription_id}/revoke")
    def push_revoke(subscription_id: str, body: Command, authorization: str | None = Header(default=None),
                    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"id": subscription_id}, lambda: (
            company.revoke_push_subscription(ident["principal_id"], subscription_id), 200))

    @app.post("/api/v1/push/notify")
    def push_notify(body: Command, authorization: str | None = Header(default=None),
                    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        kind = payload.get("kind") or "owner_inbox"
        subject = payload.get("subject") or "FS-Corporation test notification"
        extra = {k: v for k, v in payload.items() if k not in {"kind", "subject"}}
        return run(ident, idempotency_key, payload, lambda: (
            company.notify_push(kind, subject, extra), 200))

    @app.post("/api/v1/owner-inbox/{request_id}/respond")
    def owner_inbox_respond(request_id: str, body: Command, authorization: str | None = Header(default=None),
                              idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"id": request_id}, lambda: (
            company.respond_owner_request(ident["principal_id"], request_id, payload["response"],
                                          payload.get("close", True)), 200))

    @app.post("/api/v1/projects/{project_id}/dispatch-brief")
    def dispatch_brief(project_id: str, body: Command, authorization: str | None = Header(default=None),
                       idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"project_id": project_id}, lambda: (
            {"dispatches": company.dispatch_project_brief(
                ident["principal_id"], project_id, payload["brief"],
                payload["department_budgets"], payload["acceptance_criteria"],
                payload.get("due_at"))}, 200))

    @app.get("/api/v1/projects/{project_id}/request-options")
    def request_options(project_id: str, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        try:
            options = company.dispatch_options(project_id)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {"fields": {k: options["fields"][k] for k in ("brief", "acceptance_criteria")},
                "departments": [{"id": d["id"], "name": d["name"], "dispatchable": d["dispatchable"]}
                                for d in options["departments"]]}

    @app.get("/api/v1/projects/{project_id}/dispatch-options")
    def dispatch_options(project_id: str, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        try:
            return company.dispatch_options(project_id)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/projects/{project_id}/dispatch-recommend")
    def dispatch_recommend(
            project_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        use_live = payload.get("use_live", True)
        unknown = payload.keys() - {"use_live"}
        if unknown:
            raise HTTPException(status_code=422, detail=f"Unknown fields: {sorted(unknown)}")
        return run(
            ident, idempotency_key, payload | {"project_id": project_id},
            lambda: (company.recommend_dispatch(
                ident["principal_id"], project_id, use_live=bool(use_live)), 200),
        )

    @app.get("/api/v1/events/stream")
    async def events_stream(
        request: Request,
        cursor: int = 0,
        authorization: str | None = Header(default=None),
    ):
        ident = principal(authorization)
        scoped(ident, "audit.read")
        idle = float(company.effective_setting("FS_CORP_SSE_IDLE_SEC"))

        async def _wait_interruptible(seconds: float) -> bool:
            """Sleep up to *seconds*, returning False immediately on shutdown or disconnect."""
            deadline = asyncio.get_running_loop().time() + seconds
            while True:
                if shutdown_flag.is_set() or await request.is_disconnected():
                    return False
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    return True
                step = min(remaining, 0.25)
                ev = shutdown_state.get("event")
                ev_loop = shutdown_state.get("loop")
                if isinstance(ev, asyncio.Event) and ev_loop is asyncio.get_running_loop():
                    try:
                        await asyncio.wait_for(ev.wait(), timeout=step)
                        return False
                    except asyncio.TimeoutError:
                        continue
                await asyncio.sleep(step)

        async def generate():
            pos = cursor
            try:
                while not shutdown_flag.is_set():
                    if idle > 0 and await request.is_disconnected():
                        return
                    try:
                        page = company.events_page(pos, 20)
                    except sqlite3.ProgrammingError:
                        return
                    for item in page["items"]:
                        pos = item["seq"]
                        frame = {
                            "seq": item["seq"], "kind": item["kind"], "at": item["at"]}
                        try:
                            activity = company.activity_for_event(item["seq"])
                        except sqlite3.ProgrammingError:
                            return
                        if activity and activity.get("room_id"):
                            frame["room_id"] = activity["room_id"]
                        yield f"data: {json.dumps(frame)}\n\n"
                    if idle <= 0:
                        return
                    if len(page["items"]) < 20:
                        if not await _wait_interruptible(idle):
                            return
            except asyncio.CancelledError:
                return

        return StreamingResponse(
            generate(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.post("/api/v1/projects")
    def projects(body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        def go():
            if payload.get("platform") or payload.get("domain") == "hardware":
                return company.enroll_hardware_project(
                    ident["principal_id"], payload["id"], payload.get("brief", "enrolled"),
                    payload.get("platform", "generic-sbc"), payload.get("classification", "internal")), 200
            return {"id": company.enroll_project(ident["principal_id"], payload["id"], payload.get("brief", "enrolled"), payload.get("classification", "internal"))}, 200
        return run(ident, idempotency_key, payload, go)

    @app.post("/api/v1/projects/{project_id}/tasks")
    def create_task(project_id: str, body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "task.create")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"project_id": project_id}, lambda: (dict(company.queue_task(ident["principal_id"], project_id, payload["action"], payload["cost"], payload.get("task_id"))), 200))

    @app.post("/api/v1/tasks/{task_id}/dispatch")
    def dispatch(task_id: str, body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "task.dispatch")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"task_id": task_id}, lambda: (dict(company.dispatch_queued(task_id, payload.get("approval"))), 200))

    @app.post("/api/v1/tasks/{task_id}/dispatch-worker")
    def dispatch_worker(task_id: str, body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "task.dispatch")
        payload = envelope(ident, body)
        worker_id = payload.get("worker_id") or ident["principal_id"]
        host_id = (payload.get("worker_host_id") or "").strip() or None
        placement = "explicit" if host_id else None
        scratch = payload.get("scratch_root") or os.environ.get("FS_CORP_WORKER_SCRATCH") or tempfile.mkdtemp(prefix="company-worker-")
        if not host_id:
            from company.worker_hosts import choose_ready_remote_host_id, prefer_remote_workers
            if prefer_remote_workers(company):
                host_id = choose_ready_remote_host_id(company)
                if not host_id:
                    raise HTTPException(
                        status_code=422,
                        detail="FS_CORP_PREFER_REMOTE_WORKERS is set but no ready remote worker host",
                    )
                placement = "auto"
        if host_id:
            return run(ident, idempotency_key, payload | {"task_id": task_id, "worker_host_id": host_id, "placement": placement}, lambda: (
                dict(company.dispatch_queued_isolated(
                    worker_id, task_id, scratch, payload.get("approval"),
                    runtime="remote_agent", worker_host_id=host_id,
                    actor=ident["principal_id"], placement=placement or "explicit")), 200))
        from company.worker_status import resolve_worker_runtime
        try:
            runtime = resolve_worker_runtime(payload.get("runtime"), company=company)
        except (ValueError, NotImplementedError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return run(ident, idempotency_key, payload | {"task_id": task_id, "runtime": runtime}, lambda: (
            dict(company.dispatch_queued_isolated(worker_id, task_id, scratch, payload.get("approval"), runtime=runtime)), 200))

    @app.post("/api/v1/tasks/{task_id}/accept")
    def accept(task_id: str, body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "artifact.accept")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"task_id": task_id}, lambda: (company.accept_project(ident["principal_id"], task_id, payload["artifact_hash"]) or {"task_id": task_id, "status": "accepted"}, 200))

    @app.post("/api/v1/tasks/{task_id}/quality-inspect")
    def quality_inspect(task_id: str, body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "quality.inspect")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"task_id": task_id}, lambda: (company.inspect_quality(
            ident["principal_id"], task_id, payload["artifact_hash"], payload["verdict"]), 200))

    @app.get("/api/v1/hr/development")
    def hr_development(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        try:
            return company.development_roster(ident["principal_id"])
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @app.post("/api/v1/employees")
    def hire(body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        payload = envelope(ident, body)

        def _do_hire():
            emp_type = payload.get("employee_type")
            if emp_type is None and payload.get("is_human"):
                emp_type = "human"
            attrs = dict(payload.get("attributes") or {})
            pos_id = payload["position_id"]
            if payload.get("ensure_position") and ":" in str(pos_id):
                dept_id, role_title = str(pos_id).split(":", 1)
                company.ensure_department_seat(dept_id)
                if not company.db.execute("SELECT 1 FROM positions WHERE id=?", (pos_id,)).fetchone():
                    company.create_position(ident["principal_id"], department_id=dept_id, title=role_title.strip())
            res = company.hire_employee(
                ident["principal_id"],
                payload["id"],
                pos_id,
                payload["display_name"],
                attrs,
                payload["background"],
                employee_type=emp_type,
            )
            if payload.get("headline"):
                company.update_worker_profile(
                    ident["principal_id"], payload["id"], headline=str(payload["headline"]).strip()[:160]
                )
            if payload.get("assign_position") or payload.get("assign_as_head"):
                dept_id = str(pos_id).split(":", 1)[0]
                company.ensure_department_seat(dept_id)
                if not company.db.execute("SELECT 1 FROM positions WHERE id=?", (pos_id,)).fetchone():
                    company.create_position(
                        ident["principal_id"], department_id=dept_id, title=str(pos_id).split(":", 1)[1].strip()
                    )
                company.assign_position(ident["principal_id"], pos_id, payload["id"])
                if payload.get("assign_as_head"):
                    company.appoint_head(ident["principal_id"], dept_id, payload["id"])
            return res, 200

        return run(ident, idempotency_key, payload, _do_hire)

    @app.get("/api/v1/employees/{employee_id}")
    def get_employee(employee_id: str, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        try:
            company._hr_or_ceo(ident["principal_id"])
            return company.employee(employee_id)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/employees/{employee_id}/ladder")
    def employee_ladder(employee_id: str,
                        authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        try:
            return company.employee_ladder(employee_id)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/promotions")
    def promotions(status: str | None = None,
                   authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        try:
            return company.list_promotions(status)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/staffing-proposals")
    def staffing_proposals(
            status: str | None = None,
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        try:
            return company.list_staffing_proposals(status)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/staffing-proposals")
    def create_staffing_proposal(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        return run(
            ident,idempotency_key,payload,
            lambda: (
                company.create_staffing_proposal(
                    ident["principal_id"],**payload),200))

    @app.post("/api/v1/staffing-proposals/scan")
    def scan_staffing_proposals(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        if payload:
            raise HTTPException(
                status_code=422,detail=f"Unknown fields: {sorted(payload)}")
        return run(
            ident,idempotency_key,payload,
            lambda: (company.scan_staffing_gaps(ident["principal_id"]),200))

    @app.post("/api/v1/staffing-proposals/{proposal_id}/decision")
    def decide_staffing_proposal(
            proposal_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        return run(
            ident,idempotency_key,payload | {"proposal_id":proposal_id},
            lambda: (
                company.decide_staffing_proposal(
                    ident["principal_id"],proposal_id,payload["decision"]),200))

    @app.post("/api/v1/employees/{employee_id}/promotions")
    def propose_promotion(
            employee_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        return run(
            ident, idempotency_key, payload | {"employee_id":employee_id},
            lambda: (
                company.propose_promotion(
                    ident["principal_id"],employee_id,payload.get("to_level_id")),
                200,
            ),
        )

    @app.post("/api/v1/promotions/{promotion_id}/decision")
    def decide_promotion(
            promotion_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        return run(
            ident, idempotency_key, payload | {"promotion_id":promotion_id},
            lambda: (
                company.decide_promotion(
                    ident["principal_id"],promotion_id,payload["decision"]),
                200,
            ),
        )

    @app.get("/api/v1/employees/{employee_id}/training")
    def employee_training(employee_id: str, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        try:
            return company.training_file(ident["principal_id"], employee_id)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/training/schedule")
    def schedule_training(body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: ({"training": company.schedule_company_training(ident["principal_id"])}, 200))

    @app.post("/api/v1/employees/{employee_id}/goals")
    def set_goal(employee_id: str, body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"employee_id": employee_id}, lambda: (company.set_performance_goal(
            ident["principal_id"], employee_id, payload["title"], payload["target"], payload["period"]), 200))

    @app.post("/api/v1/employees/{employee_id}/reviews")
    def review_employee(employee_id: str, body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"employee_id": employee_id}, lambda: (company.record_performance_review(
            ident["principal_id"], employee_id, payload["score"], payload["notes"]), 200))

    @app.get("/api/v1/employees/{employee_id}/performance")
    def employee_performance(employee_id: str, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        try:
            return company.performance_trend(ident["principal_id"], employee_id)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/model-assignments")
    def models(body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "model.assign")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: ({"id": company.assign_model(ident["principal_id"], payload["scope_kind"], payload["scope_id"], payload["profile_id"])}, 200))

    @app.get("/api/v1/signals")
    def list_signals_route(limit: int = 50, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return {"signals": company.list_signals(limit=limit)}

    @app.post("/api/v1/signals")
    def signals(body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "intelligence.ingest")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: ({"id": company.ingest_signal(**payload)}, 200))

    @app.get("/api/v1/impact-briefs")
    def list_impact_briefs(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return {"briefs": company.list_impact_briefs()}

    @app.post("/api/v1/impact-briefs")
    def create_impact_brief(body: Command, authorization: str | None = Header(default=None),
                            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "intelligence.ingest")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (
            company.create_impact_brief(
                payload["signal_id"], payload["project_id"], payload["affected_summary"],
                payload["recommended_action"], payload.get("cost_cents", 0), payload["authority"]),
            200))

    @app.post("/api/v1/signals/{signal_id}/correct")
    def correct_signal(signal_id: str, body: Command, authorization: str | None = Header(default=None),
                       idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "intelligence.ingest")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"signal_id": signal_id}, lambda: (
            company.correct_signal(signal_id, payload["note"]), 200))

    @app.post("/api/v1/expansions")
    def expansions(body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "facilities.propose")
        payload = envelope(ident, body)
        def go():
            company.cost_expansion(ident["principal_id"], payload["id"], payload.get("estimate_cents", 0))
            return {"id": payload["id"], "status": "costed"}, 200
        return run(ident, idempotency_key, payload, go)

    @app.post("/api/v1/expansions/{eid}/decision")
    def expansion_decision(eid: str, body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "facilities.approve")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"id": eid}, lambda: (company.approve_expansion(ident["principal_id"], eid) or {"id": eid, "status": "approved"}, 200))

    @app.get("/api/v1/events")
    def events(cursor: int = 0, limit: int = 50, project_id: str | None = None, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "audit.read")
        return company.events_page(cursor, limit, project_id)

    @app.get("/api/v1/projects/{project_id}/skills")
    def project_skills(project_id: str, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        row = company.db.execute("SELECT * FROM project_capabilities WHERE project_id=?", (project_id,)).fetchone()
        assignments = [dict(r) for r in company.db.execute(
            "SELECT * FROM learning_assignments WHERE project_id=? ORDER BY created_at", (project_id,))]
        return {"project_id": project_id, "capabilities": dict(row) if row else None,
                "gaps": company.project_skill_gaps(project_id), "learning": assignments}

    @app.post("/api/v1/learning/{assignment_id}/study")
    def study(assignment_id: str, body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "intelligence.ingest")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"id": assignment_id}, lambda: ({"signal_id": company.study_skill(
            ident["principal_id"], assignment_id, payload["source"], payload["title"],
            payload["published_at"], payload["observed_at"], payload.get("summary", ""))}, 200))

    @app.post("/api/v1/learning/{assignment_id}/study-url")
    def study_url(assignment_id: str, body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "intelligence.ingest")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"id": assignment_id}, lambda: (
            company.study_skill_from_url(ident["principal_id"], assignment_id, payload.get("url", "")), 200))

    @app.post("/api/v1/learning/{assignment_id}/certify")
    def certify(assignment_id: str, body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "artifact.accept")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"id": assignment_id}, lambda: ({"skill_id": company.certify_skill(ident["principal_id"], assignment_id)}, 200))

    @app.get("/api/v1/slos")
    def list_slos(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.list_slos()

    @app.post("/api/v1/slos/{slo_id}/observations")
    def record_slo(slo_id: str, body: Command, authorization: str | None = Header(default=None),
                   idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"slo_id": slo_id}, lambda: (
            company.record_slo_observation(
                ident["principal_id"], slo_id, payload["value"], payload["source"],
                payload["window_start"], payload["window_end"]), 200))

    @app.post("/api/v1/projects/{project_id}/github-enrollment")
    def github_enroll(project_id: str, body: Command, authorization: str | None = Header(default=None),
                      idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"project_id": project_id}, lambda: (
            company.enroll_github(
                ident["principal_id"], project_id,
                str(payload["upstream_repo_id"]), str(payload["fork_repo_id"]),
                payload.get("protected_branches") or ["main"],
                payload["branch_prefix"], payload.get("permitted_actions") or ["open_pr"]),
            200))

    @app.post("/api/v1/projects/{project_id}/github-assign")
    def github_assign(project_id: str, body: Command, authorization: str | None = Header(default=None),
                      idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        """Paste upstream github.com address; create/reuse same-owner {repo}-corp; enroll."""
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"project_id": project_id}, lambda: (
            company.assign_github_by_address(
                ident["principal_id"], project_id, str(payload.get("upstream") or "")),
            200))

    @app.get("/api/v1/finance/summary")
    def finance_summary(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.finance_summary()

    @app.get("/api/v1/finance/invoices")
    def finance_list_invoices(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return {"invoices": company.list_invoices()}

    @app.get("/api/v1/finance/invoices/{invoice_id}")
    def finance_get_invoice(invoice_id: str, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.get_invoice(invoice_id)

    @app.post("/api/v1/finance/invoices")
    def finance_create_invoice(body: Command, authorization: str | None = Header(default=None),
                               idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (
            company.create_invoice(
                ident["principal_id"], payload["period_start"], payload["period_end"]), 200))

    @app.get("/api/v1/finance/adjustments")
    def finance_list_adjustments(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return {"adjustments": company.list_finance_adjustments()}

    @app.get("/api/v1/finance/billed-costs")
    def finance_list_billed_costs(
        authorization: str | None = Header(default=None),
        include_fully_credited: bool = Query(default=False),
        limit: int = Query(default=100, ge=1, le=500),
    ):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return {
            "billed_costs": company.list_billed_costs(
                limit=limit, include_fully_credited=include_fully_credited),
        }

    @app.post("/api/v1/finance/adjustments")
    def finance_post_adjustment(body: Command, authorization: str | None = Header(default=None),
                                idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (
            company.post_finance_adjustment(
                ident["principal_id"],
                kind=payload["kind"],
                billed_cost_id=payload["billed_cost_id"],
                reason=payload["reason"],
                amount_cents=payload.get("amount_cents"),
                invoice_id=payload.get("invoice_id"),
            ), 200))

    @app.get("/api/v1/finance/budget-periods")
    def finance_list_budget_periods(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return {"periods": company.list_budget_periods_finance()}

    @app.post("/api/v1/finance/budget-periods")
    def finance_set_budget_period(body: Command, authorization: str | None = Header(default=None),
                                  idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (
            {"id": company.set_budget_period(
                ident["principal_id"],
                payload.get("scope") or "company",
                payload["period_start"],
                payload["period_end"],
                payload["limit_cents"],
            )}, 200))

    @app.post("/api/v1/finance/budget-periods/{period_id}/close")
    def finance_close_budget_period(period_id: str, body: Command,
                                    authorization: str | None = Header(default=None),
                                    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"period_id": period_id}, lambda: (
            company.close_budget_period(ident["principal_id"], period_id), 200))

    @app.post("/api/v1/finance/budget-periods/{period_id}/open-next")
    def finance_open_next_budget_period(
            period_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"period_id": period_id}, lambda: (
            company.open_next_budget_period(
                ident["principal_id"],
                period_id,
                scope=payload.get("scope"),
                period_start=payload.get("period_start"),
                period_end=payload.get("period_end"),
                limit_cents=payload.get("limit_cents"),
            ), 200))

    @app.get("/api/v1/finance/provider-invoices")
    def finance_list_provider_invoices(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return {"provider_invoices": company.list_provider_invoices()}

    @app.get("/api/v1/finance/provider-invoices/{invoice_id}")
    def finance_get_provider_invoice(invoice_id: str,
                                     authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.get_provider_invoice(invoice_id)

    @app.post("/api/v1/finance/provider-invoices")
    def finance_create_provider_invoice(body: Command,
                                        authorization: str | None = Header(default=None),
                                        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (
            company.create_provider_invoice(
                ident["principal_id"],
                provider=payload["provider"],
                external_id=payload["external_id"],
                total_cents=payload["total_cents"],
                issued_at=payload["issued_at"],
                note=payload.get("note") or ""), 200))

    @app.post("/api/v1/finance/provider-invoices/import-csv")
    def finance_import_provider_invoices_csv(body: Command,
                                             authorization: str | None = Header(default=None),
                                             idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (
            company.import_provider_invoices_csv(
                ident["principal_id"],
                payload.get("csv_text", "")), 200))

    @app.post("/api/v1/finance/provider-invoices/{invoice_id}/allocations")
    def finance_allocate_provider_invoice(invoice_id: str, body: Command,
                                          authorization: str | None = Header(default=None),
                                          idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"invoice_id": invoice_id}, lambda: (
            company.allocate_provider_invoice(
                ident["principal_id"], invoice_id,
                billed_cost_id=payload["billed_cost_id"],
                allocated_cents=payload["allocated_cents"]), 200))

    @app.post("/api/v1/finance/provider-invoices/{invoice_id}/void")
    def finance_void_provider_invoice(invoice_id: str, body: Command,
                                      authorization: str | None = Header(default=None),
                                      idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"invoice_id": invoice_id}, lambda: (
            company.void_provider_invoice(ident["principal_id"], invoice_id), 200))

    @app.get("/api/v1/github/status")
    def github_status(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        from company.github_app import status_summary
        return status_summary()

    @app.post("/api/v1/github/webhooks")
    async def github_webhooks(
        request: Request,
        x_github_event: str | None = Header(default=None),
        x_github_delivery: str | None = Header(default=None),
        x_hub_signature_256: str | None = Header(default=None),
    ):
        """GitHub App webhook ingress. Auth is HMAC only; no bearer token."""
        from company.github_webhooks import WebhookError, parse_and_verify
        body = await request.body()
        try:
            event, delivery_id, payload = parse_and_verify(
                body=body,
                event=x_github_event,
                delivery_id=x_github_delivery,
                signature_header=x_hub_signature_256,
            )
        except WebhookError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
        return company.ingest_github_webhook(event, delivery_id, payload)

    @app.get("/api/v1/model/status")
    def model_status(probe: bool = False, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        company._sync_local_secrets()
        from company.model_provider import status_summary
        return status_summary(probe=bool(probe))

    @app.get("/api/v1/feeds")
    def list_feeds(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return {"feeds": company.list_feed_sources()}

    @app.post("/api/v1/feeds")
    def approve_feed(body: Command, authorization: str | None = Header(default=None),
                     idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (
            company.approve_feed_source(ident["principal_id"], payload["id"], payload["url"]), 200))

    @app.post("/api/v1/feeds/{source_id}/pause")
    def pause_feed(source_id: str, body: Command, authorization: str | None = Header(default=None),
                   idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"source_id": source_id}, lambda: (
            company.pause_feed_source(ident["principal_id"], source_id), 200))

    @app.post("/api/v1/feeds/{source_id}/revoke")
    def revoke_feed(source_id: str, body: Command, authorization: str | None = Header(default=None),
                    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"source_id": source_id}, lambda: (
            company.revoke_feed_source(ident["principal_id"], source_id), 200))

    @app.post("/api/v1/feeds/{source_id}/poll")
    def poll_feed(source_id: str, body: Command, authorization: str | None = Header(default=None),
                  idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"source_id": source_id}, lambda: (
            company.poll_market_feed(source_id, actor=ident["principal_id"]), 200))

    @app.get("/api/v1/push/status")
    def push_status(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        from company.push_vapid import status_summary
        return status_summary()

    @app.get("/api/v1/workers/status")
    def workers_status(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        from company.worker_status import status_summary
        return status_summary(company=company)

    @app.get("/api/v1/worker-hosts")
    def worker_hosts_list(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return {"hosts": company.list_worker_hosts()}

    @app.post("/api/v1/worker-hosts")
    def worker_hosts_create(
            body: Command, authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (
            company.create_worker_host(
                ident["principal_id"],
                label=payload.get("label"),
                base_url=payload.get("base_url")), 200))

    @app.post("/api/v1/worker-hosts/{host_id}/enable")
    def worker_hosts_enable(
            host_id: str, body: Command, authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"host_id": host_id}, lambda: (
            company.set_worker_host_enabled(ident["principal_id"], host_id, True), 200))

    @app.post("/api/v1/worker-hosts/{host_id}/disable")
    def worker_hosts_disable(
            host_id: str, body: Command, authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"host_id": host_id}, lambda: (
            company.set_worker_host_enabled(ident["principal_id"], host_id, False), 200))

    @app.delete("/api/v1/worker-hosts/{host_id}")
    def worker_hosts_delete(
            host_id: str, authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = {"host_id": host_id}
        return run(ident, idempotency_key, payload, lambda: (
            company.delete_worker_host(ident["principal_id"], host_id), 200))

    @app.post("/api/v1/worker-hosts/{host_id}/heartbeat")
    def worker_hosts_heartbeat(
            host_id: str,
            body: dict | None = None,
            authorization: str | None = Header(default=None),
            x_worker_host_token: str | None = Header(default=None, alias="X-Worker-Host-Token")):
        token = None
        if x_worker_host_token:
            token = x_worker_host_token.strip()
        elif authorization and authorization.lower().startswith("bearer "):
            token = authorization.split(" ", 1)[1].strip()
        if not token:
            raise HTTPException(status_code=401, detail="unauthenticated")
        meta = None
        if isinstance(body, dict):
            meta = body.get("meta", body) if body else None
            if meta == {}:
                meta = None
        try:
            return company.record_worker_host_heartbeat(host_id, token, meta=meta)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    def _host_token(authorization: str | None, x_worker_host_token: str | None) -> str:
        if x_worker_host_token:
            return x_worker_host_token.strip()
        if authorization and authorization.lower().startswith("bearer "):
            return authorization.split(" ", 1)[1].strip()
        raise HTTPException(status_code=401, detail="unauthenticated")

    @app.get("/api/v1/worker-hosts/{host_id}/jobs")
    def worker_host_jobs(
            host_id: str,
            status: str | None = "queued",
            authorization: str | None = Header(default=None),
            x_worker_host_token: str | None = Header(default=None, alias="X-Worker-Host-Token")):
        token = _host_token(authorization, x_worker_host_token)
        try:
            return {"jobs": company.list_remote_host_jobs(host_id, token, status=status)}
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @app.post("/api/v1/worker-hosts/{host_id}/jobs/{job_id}/claim")
    def worker_host_job_claim(
            host_id: str, job_id: str,
            authorization: str | None = Header(default=None),
            x_worker_host_token: str | None = Header(default=None, alias="X-Worker-Host-Token")):
        token = _host_token(authorization, x_worker_host_token)
        try:
            return company.claim_remote_job(host_id, token, job_id)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/worker-hosts/{host_id}/jobs/{job_id}/gateway")
    def worker_host_job_gateway(
            host_id: str, job_id: str, body: dict | None = None,
            authorization: str | None = Header(default=None),
            x_worker_host_token: str | None = Header(default=None, alias="X-Worker-Host-Token")):
        token = _host_token(authorization, x_worker_host_token)
        payload = body if isinstance(body, dict) else {}
        try:
            return company.gateway_remote_job(host_id, token, job_id, payload)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/worker-hosts/{host_id}/jobs/{job_id}/renew")
    def worker_host_job_renew(
            host_id: str, job_id: str,
            authorization: str | None = Header(default=None),
            x_worker_host_token: str | None = Header(default=None, alias="X-Worker-Host-Token")):
        token = _host_token(authorization, x_worker_host_token)
        try:
            return company.renew_remote_job(host_id, token, job_id)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/worker-hosts/{host_id}/jobs/{job_id}/complete")
    def worker_host_job_complete(
            host_id: str, job_id: str, body: dict | None = None,
            authorization: str | None = Header(default=None),
            x_worker_host_token: str | None = Header(default=None, alias="X-Worker-Host-Token")):
        token = _host_token(authorization, x_worker_host_token)
        payload = body if isinstance(body, dict) else {}
        status = payload.get("status") or "completed"
        result = payload.get("result")
        runtime = payload.get("runtime")
        try:
            return company.complete_remote_job(
                host_id, token, job_id, status=status, result=result, runtime=runtime)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/chatdev/status")
    def chatdev_status(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        from company.chatdev_runtime import status_summary
        return status_summary(company=company)

    @app.get("/api/v1/remote-access")
    def remote_access(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        status = company.remote_access_status()
        try:
            company._ceo(ident["principal_id"])
            status["paired_devices"] = company.list_paired_devices(ident["principal_id"])
        except PermissionError:
            status["paired_devices"] = []
        return status

    @app.post("/api/v1/remote-access/revoke/{principal_id}")
    def remote_revoke(principal_id: str, body: Command, authorization: str | None = Header(default=None),
                      idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"principal_id": principal_id}, lambda: (
            company.revoke_paired_device(ident["principal_id"], principal_id), 200))

    @app.post("/api/v1/remote-access/pairing")
    def remote_pairing(request: Request, body: Command, authorization: str | None = Header(default=None),
                       idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        public = (
            company.effective_setting("FS_CORP_PUBLIC_URL") or str(request.base_url)
        ).rstrip("/")
        access_level = (payload.get("access_level") or "admin").strip()
        return run(ident, idempotency_key, payload, lambda: (
            company.create_pairing_ticket(ident["principal_id"], public, access_level=access_level), 200))

    @app.post("/api/v1/remote-access/redeem")
    def remote_redeem(body: Command):
        ticket = (body.payload or {}).get("ticket")
        try:
            return company.redeem_pairing_ticket(ticket)
        except LookupError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/floorplans")
    def floorplans(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.list_floorplans()

    @app.get("/api/v1/sprite-sets")
    def sprite_sets(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.list_sprite_sets()

    @app.get("/api/v1/workers/blueprint/template")
    def worker_blueprint_template_route(
            raw: bool = Query(default=False),
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped_any(ident, "organization.read", "company.read")
        from company.custom_worker import worker_blueprint_template
        tpl = worker_blueprint_template(company)
        if raw:
            return Response(
                content=tpl["markdown"],
                media_type="text/markdown; charset=utf-8",
                headers={
                    "Content-Disposition": 'attachment; filename="custom-worker-template.md"',
                    "X-Content-Type-Options": "nosniff",
                },
            )
        return tpl

    @app.post("/api/v1/workers/blueprint/preview")
    def worker_blueprint_preview_route(
            body: Command,
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        payload = envelope(ident, body)
        from company.custom_worker import preview_custom_worker
        res = preview_custom_worker(
            company,
            str(payload.get("markdown") or ""),
            sprite_image_base64=payload.get("sprite_image_base64"),
            sprite_filename=payload.get("sprite_filename") or payload.get("filename"),
            overrides=payload.get("overrides") if isinstance(payload.get("overrides"), dict) else None,
        )
        res.pop("_validated_image", None)
        return res

    @app.post("/api/v1/workers/custom")
    def create_custom_worker_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        markdown_text = str(payload.get("markdown") or "")
        sprite_b64 = payload.get("sprite_image_base64")
        sprite_filename = payload.get("sprite_filename") or payload.get("filename")
        overrides = payload.get("overrides") if isinstance(payload.get("overrides"), dict) else None
        from company.custom_worker import create_custom_worker, parse_worker_markdown
        # Enforce model.assign scope if blueprint or overrides request a direct model pin
        pre = parse_worker_markdown(markdown_text, overrides=overrides)
        if pre.get("parsed", {}).get("model_profile"):
            scoped(ident, "model.assign")
        idem_payload = {
            "action": "worker.custom.create",
            "markdown_sha256": hashlib.sha256(markdown_text.encode("utf-8")).hexdigest(),
            "sprite_sha256": (
                hashlib.sha256(str(sprite_b64).encode("utf-8")).hexdigest()
                if sprite_b64
                else None
            ),
            "sprite_filename": sprite_filename,
            "overrides": overrides,
        }
        return run(
            ident,
            idempotency_key,
            idem_payload,
            lambda: (
                create_custom_worker(
                    company,
                    ident["principal_id"],
                    markdown_text,
                    sprite_image_base64=sprite_b64,
                    sprite_filename=sprite_filename,
                    overrides=overrides,
                ),
                201,
            ),
        )

    @app.get("/api/v1/workers/{employee_id}/blueprint.md")
    def export_worker_blueprint_route(
            employee_id: str,
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        from company.custom_worker import export_worker_markdown
        try:
            md_text = export_worker_markdown(company, employee_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        safe_name = "".join(ch if (ch.isalnum() or ch in "._-") else "-" for ch in employee_id).strip(".-") or "worker"
        return Response(
            content=md_text,
            media_type="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{safe_name}.md"',
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.get("/api/v1/workers/{employee_id}/sprite-image")
    def get_worker_sprite_image_route(
            employee_id: str,
            request: Request,
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped_any(ident, "company.read", "organization.read")
        row = company.get_worker_sprite_image(employee_id)
        if not row:
            raise HTTPException(status_code=404, detail="Custom sprite image not found")
        etag = f'"{row["sha256"][:24]}"'
        if request.headers.get("if-none-match") == etag:
            return Response(status_code=304, headers={"ETag": etag})
        return Response(
            content=bytes(row["image_bytes"]),
            media_type=str(row["mime_type"]),
            headers={
                "ETag": etag,
                "Cache-Control": "private, max-age=86400",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'",
            },
        )

    @app.post("/api/v1/workers/{employee_id}/sprite-image")
    def set_worker_sprite_image_route(
            employee_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        sprite_b64 = payload.get("sprite_image_base64")
        if not sprite_b64 or not isinstance(sprite_b64, str):
            raise HTTPException(status_code=422, detail="sprite_image_base64 is required")
        filename = payload.get("filename") or payload.get("sprite_filename") or "sprite.png"
        from company.custom_worker import decode_sprite_image_base64
        idem_payload = {
            "action": "worker.sprite_image.set",
            "employee_id": employee_id,
            "filename": filename,
            "image_hash": hashlib.sha256(sprite_b64.encode("utf-8")).hexdigest(),
        }

        def _apply():
            decoded = decode_sprite_image_base64(sprite_b64, filename=filename)
            meta = company.set_worker_sprite_image(
                ident["principal_id"],
                employee_id,
                decoded["bytes"],
                filename=decoded["filename"],
            )
            return {"employee_id": employee_id, "custom_image": meta, "sprite": company._worker_sprite(employee_id)}, 200

        return run(ident, idempotency_key, idem_payload, _apply)

    @app.delete("/api/v1/workers/{employee_id}/sprite-image")
    def delete_worker_sprite_image_route(
            employee_id: str,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        return run(
            ident,
            idempotency_key,
            {"action": "worker.sprite_image.delete", "employee_id": employee_id},
            lambda: (company.delete_worker_sprite_image(ident["principal_id"], employee_id), 200),
        )

    @app.get("/api/v1/workers/{employee_id}/card")
    def worker_card(
            employee_id: str,
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        try:
            return company.worker_card(employee_id)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/workers/{employee_id}/sprite")
    def worker_sprite(
            employee_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        return run(
            ident, idempotency_key, payload | {"employee_id": employee_id},
            lambda: (
                company.set_worker_sprite(
                    ident["principal_id"], employee_id, **payload), 200))

    @app.patch("/api/v1/workers/{employee_id}/profile")
    def worker_profile(
            employee_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        return run(
            ident, idempotency_key, payload | {"employee_id": employee_id},
            lambda: (
                company.update_worker_profile(
                    ident["principal_id"], employee_id, **payload), 200))

    @app.get("/api/v1/recruiting/openings")
    def recruiting_openings_route(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        from company.auto_bootstrap import api_connection_status
        from company.recruiting import list_openings, select_ranked_active_models
        openings = list_openings(company)
        conn = api_connection_status(company)
        best_model = None
        available_models = []
        if conn.get("connected"):
            try:
                ranked, _ = select_ranked_active_models(company)
                available_models = [
                    {
                        "profile_id": p["id"],
                        "provider": (p.get("body") or {}).get("provider"),
                        "model": (p.get("body") or {}).get("model"),
                    }
                    for p in ranked
                ]
                best_model = available_models[0] if available_models else None
            except PermissionError:
                best_model = None
                available_models = []
        return {
            **openings,
            "api_connection": conn,
            "best_model": best_model,
            "available_models": available_models,
        }

    @app.get("/api/v1/recruiting/candidates")
    def recruiting_candidates_route(
            status: str | None = Query(default=None),
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        from company.recruiting import list_candidates
        return list_candidates(company, status=status)

    @app.post("/api/v1/recruiting/generate-candidates")
    def recruiting_generate_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        from company.recruiting import generate_candidates
        return run(
            ident,
            idempotency_key,
            {"action": "recruiting.generate", **payload},
            lambda: (
                generate_candidates(
                    company,
                    ident["principal_id"],
                    count=int(payload.get("count") or 3),
                    department_id=payload.get("department_id") or None,
                    position_id=payload.get("position_id") or None,
                    focus_notes=str(payload.get("focus_notes") or ""),
                    profile_id=payload.get("profile_id") or None,
                ),
                200,
            ),
        )

    @app.post("/api/v1/recruiting/quick-hire-all")
    def recruiting_quick_hire_all_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        from company.recruiting import quick_hire_all_operating_seats
        return run(
            ident,
            idempotency_key,
            {"action": "recruiting.quick_hire_all", **payload},
            lambda: (
                quick_hire_all_operating_seats(
                    company,
                    ident["principal_id"],
                    profile_id=payload.get("profile_id") or None,
                    focus_notes=str(payload.get("focus_notes") or ""),
                ),
                200,
            ),
        )

    @app.post("/api/v1/recruiting/fill-all-open-positions")
    def recruiting_fill_all_open_positions_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        from company.recruiting import fill_all_open_positions
        return run(
            ident,
            idempotency_key,
            {"action": "recruiting.fill_all_open_positions", **payload},
            lambda: (
                fill_all_open_positions(
                    company,
                    ident["principal_id"],
                    department_id=(str(payload.get("department_id") or "").strip() or None),
                    include_heads=bool(payload.get("include_heads", True)),
                    include_dormant=bool(payload.get("include_dormant", True)),
                    use_ai=bool(payload.get("use_ai", True)),
                    auto_certify_onboarding=bool(payload.get("auto_certify_onboarding", True)),
                    profile_id=payload.get("profile_id") or None,
                    focus_notes=str(payload.get("focus_notes") or ""),
                ),
                200,
            ),
        )

    # ---------------------------------------------------------------- Investments, Paper Learning & Broker/Wallet Connectors
    @app.get("/api/v1/investments/overview")
    def investments_overview_route(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        from company.investments import list_investment_overview
        return list_investment_overview(company)

    @app.post("/api/v1/investments/departments/activate")
    def investments_activate_departments_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        from company.investments import ensure_investment_departments
        return run(
            ident,
            idempotency_key,
            {"action": "investments.activate_departments", **payload},
            lambda: (
                ensure_investment_departments(
                    company,
                    ident["principal_id"],
                    staff_team=bool(payload.get("staff_team", True)),
                    place_rooms=bool(payload.get("place_rooms", True)),
                ),
                200,
            ),
        )

    @app.post("/api/v1/investments/portfolios/propose")
    def investments_propose_portfolio_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        from company.investments import propose_portfolio
        cash_cents = (
            int(payload["starting_cash_cents"])
            if "starting_cash_cents" in payload and payload["starting_cash_cents"] is not None
            else int(round(float(payload.get("starting_cash_usd", 100000)) * 100))
        )
        raw_syms = payload.get("symbols")
        if isinstance(raw_syms, str):
            syms = [s.strip() for s in raw_syms.split(",") if s.strip()]
        elif isinstance(raw_syms, list):
            syms = [str(s).strip() for s in raw_syms if str(s).strip()]
        else:
            syms = None
        return run(
            ident,
            idempotency_key,
            {"action": "investments.propose_portfolio", **payload},
            lambda: (
                propose_portfolio(
                    company,
                    ident["principal_id"],
                    name=str(payload.get("name") or ""),
                    strategy_thesis=str(payload.get("strategy_thesis") or ""),
                    risk_profile=str(payload.get("risk_profile") or "balanced"),
                    starting_cash_cents=cash_cents,
                    asset_focus=str(payload.get("asset_focus") or "mixed"),
                    symbols=syms,
                    use_live_model=bool(payload.get("use_live_model", True)),
                ),
                200,
            ),
        )

    @app.get("/api/v1/investments/portfolios/{portfolio_id}")
    def investments_portfolio_detail_route(portfolio_id: str, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        from company.investments import portfolio_detail
        try:
            return portfolio_detail(company, portfolio_id)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/investments/portfolios/{portfolio_id}/approve-paper")
    def investments_approve_paper_route(
            portfolio_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        from company.investments import approve_and_fund_paper_portfolio
        return run(
            ident,
            idempotency_key,
            {"action": "investments.approve_paper", "portfolio_id": portfolio_id, **payload},
            lambda: (
                approve_and_fund_paper_portfolio(
                    company,
                    ident["principal_id"],
                    portfolio_id,
                    fetch_live_quotes=bool(payload.get("fetch_live_quotes", False)),
                ),
                200,
            ),
        )

    @app.post("/api/v1/investments/portfolios/{portfolio_id}/paper-trade")
    def investments_paper_trade_route(
            portfolio_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        from company.investments import execute_paper_trade
        notional_c = (
            int(payload["notional_cents"])
            if "notional_cents" in payload and payload["notional_cents"] is not None
            else (int(round(float(payload["notional_usd"]) * 100)) if payload.get("notional_usd") not in (None, "") else None)
        )
        price_c = (
            int(payload["price_cents"])
            if "price_cents" in payload and payload["price_cents"] is not None
            else (int(round(float(payload["price_usd"]) * 100)) if payload.get("price_usd") not in (None, "") else None)
        )
        qty_m = int(payload["quantity_micros"]) if payload.get("quantity_micros") not in (None, "") else None
        return run(
            ident,
            idempotency_key,
            {"action": "investments.paper_trade", "portfolio_id": portfolio_id, **payload},
            lambda: (
                execute_paper_trade(
                    company,
                    ident["principal_id"],
                    portfolio_id,
                    symbol=str(payload.get("symbol") or ""),
                    side=str(payload.get("side") or "buy"),
                    asset_class=(str(payload.get("asset_class") or "").strip() or None),
                    notional_cents=notional_c,
                    quantity_micros=qty_m,
                    price_cents=price_c,
                    rationale=str(payload.get("rationale") or ""),
                ),
                200,
            ),
        )

    @app.post("/api/v1/investments/portfolios/{portfolio_id}/refine")
    def investments_refine_route(
            portfolio_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        from company.investments import refine_portfolio_strategy
        return run(
            ident,
            idempotency_key,
            {"action": "investments.refine", "portfolio_id": portfolio_id, **payload},
            lambda: (
                refine_portfolio_strategy(
                    company,
                    ident["principal_id"],
                    portfolio_id,
                    notes=str(payload.get("notes") or ""),
                    use_live_model=bool(payload.get("use_live_model", True)),
                ),
                200,
            ),
        )

    @app.post("/api/v1/investments/portfolios/{portfolio_id}/risk-review")
    def investments_risk_review_route(
            portfolio_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        from company.investments import run_investment_risk_review
        return run(
            ident,
            idempotency_key,
            {"action": "investments.risk_review", "portfolio_id": portfolio_id, **payload},
            lambda: (run_investment_risk_review(company, ident["principal_id"], portfolio_id), 200),
        )

    @app.post("/api/v1/investments/portfolios/{portfolio_id}/qc-audit")
    def investments_qc_audit_route(
            portfolio_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        from company.investments import run_investment_qc_audit
        return run(
            ident,
            idempotency_key,
            {"action": "investments.qc_audit", "portfolio_id": portfolio_id, **payload},
            lambda: (run_investment_qc_audit(company, ident["principal_id"], portfolio_id), 200),
        )

    @app.post("/api/v1/investments/portfolios/{portfolio_id}/promote-live")
    def investments_promote_live_route(
            portfolio_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        from company.investments import promote_portfolio_to_live
        return run(
            ident,
            idempotency_key,
            {"action": "investments.promote_live", "portfolio_id": portfolio_id, **payload},
            lambda: (
                promote_portfolio_to_live(
                    company,
                    ident["principal_id"],
                    portfolio_id,
                    connector_id=str(payload.get("connector_id") or ""),
                ),
                200,
            ),
        )

    @app.post("/api/v1/investments/portfolios/{portfolio_id}/live-orders")
    def investments_propose_live_order_route(
            portfolio_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        from company.investments import propose_live_order
        notional_c = (
            int(payload["notional_cents"])
            if "notional_cents" in payload and payload["notional_cents"] is not None
            else int(round(float(payload.get("notional_usd") or 0) * 100))
        )
        return run(
            ident,
            idempotency_key,
            {"action": "investments.propose_live_order", "portfolio_id": portfolio_id, **payload},
            lambda: (
                propose_live_order(
                    company,
                    ident["principal_id"],
                    portfolio_id,
                    connector_id=str(payload.get("connector_id") or ""),
                    symbol=str(payload.get("symbol") or ""),
                    side=str(payload.get("side") or "buy"),
                    asset_class=(str(payload.get("asset_class") or "").strip() or None),
                    notional_cents=notional_c,
                    price_cents=(int(payload["price_cents"]) if payload.get("price_cents") not in (None, "") else None),
                    rationale=str(payload.get("rationale") or ""),
                ),
                200,
            ),
        )

    @app.post("/api/v1/investments/live-orders/{trade_id}/decide")
    def investments_decide_live_order_route(
            trade_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        from company.investments import decide_live_order
        return run(
            ident,
            idempotency_key,
            {"action": "investments.decide_live_order", "trade_id": trade_id, **payload},
            lambda: (
                decide_live_order(
                    company,
                    ident["principal_id"],
                    trade_id,
                    decision=str(payload.get("decision") or ""),
                    reason=str(payload.get("reason") or ""),
                ),
                200,
            ),
        )

    @app.post("/api/v1/investments/quotes/refresh")
    def investments_refresh_quotes_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        from company.investments import refresh_market_quotes
        return run(
            ident,
            idempotency_key,
            {"action": "investments.refresh_quotes", **payload},
            lambda: (
                refresh_market_quotes(
                    company,
                    ident["principal_id"],
                    portfolio_id=(str(payload.get("portfolio_id") or "").strip() or None),
                    symbols=(payload.get("symbols") if isinstance(payload.get("symbols"), list) else None),
                ),
                200,
            ),
        )

    @app.post("/api/v1/investments/quotes/manual")
    def investments_manual_quotes_route(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "project.enroll")
        payload = envelope(ident, body)
        from company.investments import record_manual_quotes
        return run(
            ident,
            idempotency_key,
            {"action": "investments.manual_quotes", **payload},
            lambda: (
                record_manual_quotes(
                    company,
                    ident["principal_id"],
                    list(payload.get("quotes") or []),
                    portfolio_id=(str(payload.get("portfolio_id") or "").strip() or None),
                    source=str(payload.get("source") or "manual"),
                ),
                200,
            ),
        )

    @app.get("/api/v1/investments/connectors")
    def investments_connectors_route(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        from company.investments import list_connectors
        return {"connectors": list_connectors(company)}

    @app.post("/api/v1/investments/connectors/{connector_id}/configure")
    def investments_configure_connector_route(
            connector_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        from company.investments import configure_connector
        max_order_c = (
            int(payload["max_order_cents"])
            if "max_order_cents" in payload and payload["max_order_cents"] is not None
            else int(round(float(payload.get("max_order_usd", 100)) * 100))
        )
        daily_c = (
            int(payload["daily_limit_cents"])
            if "daily_limit_cents" in payload and payload["daily_limit_cents"] is not None
            else int(round(float(payload.get("daily_limit_usd", 500)) * 100))
        )
        return run(
            ident,
            idempotency_key,
            {"action": "investments.configure_connector", "connector_id": connector_id, **payload},
            lambda: (
                configure_connector(
                    company,
                    ident["principal_id"],
                    connector_id,
                    enabled=bool(payload.get("enabled", False)),
                    environment=str(payload.get("environment") or "sandbox"),
                    max_order_cents=max_order_c,
                    daily_limit_cents=daily_c,
                    config=payload.get("config") if isinstance(payload.get("config"), dict) else {},
                ),
                200,
            ),
        )

    @app.patch("/api/v1/recruiting/candidates/{candidate_id}")
    def recruiting_update_candidate_route(
            candidate_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        from company.recruiting import update_candidate
        return run(
            ident,
            idempotency_key,
            {"candidate_id": candidate_id, **payload},
            lambda: ({"candidate": update_candidate(company, ident["principal_id"], candidate_id, payload)}, 200),
        )

    @app.post("/api/v1/recruiting/candidates/{candidate_id}/hire")
    def recruiting_hire_candidate_route(
            candidate_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        from company.recruiting import hire_candidate
        return run(
            ident,
            idempotency_key,
            {"action": "recruiting.hire", "candidate_id": candidate_id, **payload},
            lambda: (hire_candidate(company, ident["principal_id"], candidate_id, overrides=payload or None), 200),
        )

    @app.post("/api/v1/recruiting/candidates/{candidate_id}/dismiss")
    def recruiting_dismiss_candidate_route(
            candidate_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        from company.recruiting import dismiss_candidate
        return run(
            ident,
            idempotency_key,
            {"action": "recruiting.dismiss", "candidate_id": candidate_id, **payload},
            lambda: ({"candidate": dismiss_candidate(company, ident["principal_id"], candidate_id)}, 200),
        )

    @app.get("/api/v1/employees/{employee_id}/interactions")
    def employee_interactions_list_route(
            employee_id: str,
            limit: int = Query(default=20, ge=1, le=100),
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "organization.read")
        from company.recruiting import list_employee_interactions
        try:
            return list_employee_interactions(company, employee_id, limit=limit)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/employees/{employee_id}/interact")
    def employee_interact_route(
            employee_id: str,
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        from company.recruiting import interact_with_employee
        return run(
            ident,
            idempotency_key,
            {"action": "employee.interact", "employee_id": employee_id, **payload},
            lambda: (
                interact_with_employee(
                    company,
                    ident["principal_id"],
                    employee_id,
                    str(payload.get("message") or ""),
                    profile_id=payload.get("profile_id") or None,
                ),
                200,
            ),
        )

    @app.get("/api/v1/floorplans/{floorplan_id}")
    def floorplan_detail(
            floorplan_id: str,
            authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        try:
            return company.get_floorplan(floorplan_id)
        except LookupError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/floorplans")
    def floorplan_create(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        return run(
            ident, idempotency_key, payload,
            lambda: (
                company.create_floorplan(ident["principal_id"], **payload), 200))

    @app.post("/api/v1/floorplans/{floorplan_id}/rooms")
    def floorplan_room_create(
            floorplan_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        command_payload = payload | {"floorplan_id": floorplan_id}
        return run(
            ident, idempotency_key, command_payload,
            lambda: (
                company.upsert_floorplan_room(
                    ident["principal_id"], floorplan_id, **payload), 200))

    @app.patch("/api/v1/floorplans/{floorplan_id}/rooms/{room_id}")
    def floorplan_room_update(
            floorplan_id: str, room_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        command_payload = payload | {
            "floorplan_id": floorplan_id, "room_id": room_id}

        def update():
            room = company._floorplan_room(room_id)
            if room["floorplan_id"] != floorplan_id:
                raise ValueError("Room belongs to another floorplan")
            if set(payload) == {"grid_x", "grid_y"}:
                result = company.move_room(
                    ident["principal_id"], room_id,
                    payload["grid_x"], payload["grid_y"])
            else:
                result = company.upsert_floorplan_room(
                    ident["principal_id"], floorplan_id,
                    **(payload | {"id": room_id}))
            return result, 200

        return run(ident, idempotency_key, command_payload, update)

    @app.delete("/api/v1/floorplans/{floorplan_id}/rooms/{room_id}")
    def floorplan_room_delete(
            floorplan_id: str, room_id: str, body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        command_payload = payload | {
            "floorplan_id": floorplan_id, "room_id": room_id}

        def remove():
            room = company._floorplan_room(room_id)
            if room["floorplan_id"] != floorplan_id:
                raise ValueError("Room belongs to another floorplan")
            return company.remove_room(ident["principal_id"], room_id), 200

        return run(ident, idempotency_key, command_payload, remove)

    @app.post("/api/v1/floorplans/default")
    def floorplan_default(
            body: Command,
            authorization: str | None = Header(default=None),
            idempotency_key: str | None = Header(
                default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "organization.write")
        payload = envelope(ident, body)
        unknown = set(payload) - {"division_id"}
        if unknown:
            raise HTTPException(
                status_code=422, detail=f"Unknown fields: {sorted(unknown)}")
        return run(
            ident, idempotency_key, payload,
            lambda: (
                company.default_floorplan_for(
                    ident["principal_id"], payload.get("division_id")), 200))

    @app.get("/api/v1/headquarters")
    def hq(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return company.headquarters()

    @app.get("/api/v1/headquarters/rooms/{room_id}")
    def hq_room(room_id: str, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        try:
            return company.room_detail(room_id)
        except LookupError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/consultant-proposals")
    def consultant_submit(body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "consultant.propose")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: ({"id": desk.submit(ident["principal_id"], payload["proposal"])}, 200))

    @app.post("/api/v1/consultant-proposals/{pid}/decision")
    def consultant_decide(pid: str, body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "consultant.decide")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"id": pid}, lambda: (desk.decide(ident["principal_id"], pid, payload["decision"], payload.get("reason", "decision"), payload.get("expected_source_hash")) or {"id": pid}, 200))

    @app.post("/api/v1/consultant-proposals/{pid}/revise")
    def consultant_revise(pid: str, body: Command, authorization: str | None = Header(default=None), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "consultant.propose")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"id": pid}, lambda: ({"id": desk.revise(ident["principal_id"], pid, payload["proposal"])}, 200))

    @app.get("/api/v1/consultant-proposals")
    def consultant_list(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "consultant.read")
        return {"proposals": desk.list()}

    @app.get("/api/v1/consultant/reviews")
    def consultant_reviews(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "consultant.read")
        return {"reviews": company.list_consultant_reviews()}

    @app.post("/api/v1/consultant/reviews/run")
    def consultant_reviews_run(body: Command,
                               authorization: str | None = Header(default=None),
                               idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped_any(ident, "consultant.propose", "consultant.decide")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload, lambda: (
            company.run_consultant_review(
                ident["principal_id"],
                trigger_kind=payload.get("trigger_kind") or "manual",
                cooldown_hours=payload.get("cooldown_hours", 24),
            ), 200))

    @app.get("/api/v1/work-orders/measurements")
    def work_order_measurements_list(authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped_any(ident, "consultant.read", "company.read")
        return {"items": company.list_work_order_measurements()}

    @app.get("/api/v1/work-orders/{work_order_id}/measurements")
    def work_order_measurements(work_order_id: str, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped_any(ident, "consultant.read", "company.read")
        return company.get_work_order_measurements(work_order_id)

    @app.get("/api/v1/work-orders/{work_order_id}/replays")
    def work_order_replays(work_order_id: str, authorization: str | None = Header(default=None)):
        ident = principal(authorization)
        scoped(ident, "company.read")
        return {"replays": company.list_work_order_replays(work_order_id)}

    @app.post("/api/v1/work-orders/{work_order_id}/complete-outcome")
    def work_order_complete_outcome(work_order_id: str, body: Command,
                                    authorization: str | None = Header(default=None),
                                    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"work_order_id": work_order_id}, lambda: (
            company.complete_work_order_outcome(
                ident["principal_id"], work_order_id, payload["outcome"]), 200))

    @app.post("/api/v1/work-orders/{work_order_id}/replay")
    def work_order_replay(work_order_id: str, body: Command,
                          authorization: str | None = Header(default=None),
                          idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        ident = principal(authorization)
        scoped(ident, "company.pause")
        payload = envelope(ident, body)
        return run(ident, idempotency_key, payload | {"work_order_id": work_order_id}, lambda: (
            company.replay_work_order(
                ident["principal_id"], work_order_id, payload["workflow_digest"]), 200))

    @app.middleware("http")
    async def enforce_rate_limit(request: Request, call_next):
        path = request.url.path
        fstech_ident, fstech_denied = (None, None)
        desktop_ident, desktop_csrf_err = (None, None)
        if path.startswith("/api/"):
            fstech_ident, fstech_denied = _resolve_fstech_for_request(request)
            if fstech_ident is None and fstech_denied is None:
                desktop_ident, desktop_csrf_err = _resolve_desktop_for_request(request)

        tok_ident = _current_fstech_ident.set(fstech_ident)
        tok_denied = _current_fstech_denied.set(fstech_denied)
        tok_desktop = _current_desktop_ident.set(desktop_ident)
        try:
            if desktop_csrf_err:
                return JSONResponse(status_code=403, content={"detail": desktop_csrf_err})
            # Defense-in-depth: strictly reject all mutations for fs-tech.io read-only sessions
            if (
                fstech_ident
                and fstech_ident.get("kind") == "fstech_readonly"
                and request.method.upper() not in ("GET", "HEAD", "OPTIONS")
                and path != "/api/v1/auth/fstech-logout"
            ):
                return JSONResponse(
                    status_code=403,
                    content={
                        "detail": "Read-only FS-Tech.io access — ask an fs-tech.io administrator for Admin access to modify state."
                    },
                )

            if path in EXEMPT_PATHS:
                return await call_next(request)

            def too_many(retry_after: int):
                return JSONResponse(
                    status_code=429,
                    content={"detail": "rate limit exceeded"},
                    headers={"Retry-After": str(retry_after)},
                )

            if path in UNAUTH_LIMITED_PATHS:
                client_ip = request.client.host if request.client else "unknown"
                allowed, retry_after = limiter.check_unauthenticated(client_ip)
                if not allowed:
                    return too_many(retry_after)
                return await call_next(request)

            authorization = request.headers.get("authorization") or ""
            rate_principal = None
            if authorization.lower().startswith("bearer "):
                token = authorization.split(" ", 1)[1].strip()
                ident = company.identity_for_token(token)
                if ident:
                    rate_principal = ident["principal_id"]
            if rate_principal is None and fstech_ident:
                fuser = fstech_ident.get("fstech_user") or {}
                rate_principal = f"fstech:{fuser.get('username') or fstech_ident['principal_id']}"
            if rate_principal is None and desktop_ident:
                rate_principal = desktop_ident["principal_id"]
            if rate_principal:
                allowed, retry_after = limiter.check_authenticated(rate_principal)
                if not allowed:
                    return too_many(retry_after)
            return await call_next(request)
        finally:
            _current_fstech_ident.reset(tok_ident)
            _current_fstech_denied.reset(tok_denied)
            _current_desktop_ident.reset(tok_desktop)

    return app


def bootstrap_owner(company: Company, token_path: Path, principal_id="human-ceo"):
    token_path.parent.mkdir(parents=True, exist_ok=True)
    if token_path.is_file():
        # A provisioning step may have written the token file before the service
        # ever ran, so the file existing does not imply a registered identity.
        token = token_path.read_text().strip()
        if token and not company.identity_for_token(token):
            if company.db.execute("SELECT 1 FROM identities WHERE principal_id=?",
                                  (principal_id,)).fetchone():
                raise RuntimeError(
                    f"Owner identity {principal_id!r} is registered with a different token than "
                    f"{token_path}. Refusing to start with an owner token nobody can use. "
                    "Restore the matching token file or re-provision the database.")
            company.register_identity(principal_id, "owner", token, ["*"])
        return token
    import secrets
    token = secrets.token_urlsafe(32)
    if not company.identity_for_token(token) and not company.db.execute("SELECT 1 FROM identities WHERE principal_id=?", (principal_id,)).fetchone():
        company.register_identity(principal_id, "owner", token, ["*"])
    token_path.write_text(token)
    token_path.chmod(0o600)
    return token


def resolve_paths(args):
    data_dir = Path(args.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    db_path = Path(data_dir) / "company.db" if args.db == DEFAULT_DB else Path(args.db)
    token_path = Path(data_dir) / "owner.token" if args.token_file == DEFAULT_TOKEN_FILE else Path(args.token_file)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return data_dir, db_path, token_path


def main():
    parser = argparse.ArgumentParser(description="FS-Corporation control service")
    parser.add_argument("--data-dir", default=DEFAULT_DATA_DIR,
                        help="Data directory (default .local; production uses /var/lib/fs-corporation)")
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--token-file", default=DEFAULT_TOKEN_FILE)
    parser.add_argument("--allow-remote", action="store_true",
                        help="Allow binding beyond loopback (use with Tailscale or private network)")
    args = parser.parse_args()
    loopback = {"127.0.0.1", "localhost", "::1"}
    if args.host not in loopback and not args.allow_remote:
        raise SystemExit(
            "Refusing to bind a non-loopback address without --allow-remote. "
            "Use Tailscale and bind to your tailnet IP, or keep 127.0.0.1 for local-only access.")
    data_dir, db_path, token_path = resolve_paths(args)
    os.environ.setdefault("FS_CORP_DATA_DIR", str(data_dir))
    from company.local_secrets import load_local_secrets_into_env
    load_local_secrets_into_env(data_dir)
    bind_mode = "loopback" if args.host in loopback else "remote (--allow-remote)"
    companion_dist = data_dir / "companion" / "dist"
    import sys
    print(f"FS-Corporation {__version__}: bind={args.host}:{args.port} mode={bind_mode}", file=sys.stderr)
    print(f"  data-dir={data_dir} db={db_path} token-file={token_path}", file=sys.stderr)
    print(f"  companion-dist={companion_dist} (served by Caddy in production)", file=sys.stderr)
    if args.host not in loopback:
        print("WARNING: control service bound to a non-loopback address; restrict access to your private network.",
              file=sys.stderr)
    company = Company(str(db_path))
    try:
        bootstrap_owner(company, token_path)
        company.bootstrap_starter_workspace("human-ceo")
        import uvicorn
        uvicorn.run(
            create_app(company),
            host=args.host,
            port=args.port,
            log_level="info",
            timeout_graceful_shutdown=2,
        )
    finally:
        company.close()


if __name__ == "__main__":
    main()
