# Verification record

## 0.4.6 · 2026-12-28

- **728 unit & integration tests pass** via `.venv/bin/python -m unittest discover -s tests` on Python 3.14.3 (including new `tests/test_org_architect_and_human_employees.py` verifying fail-closed `403` gating without an AI key or `organization.write`, loopback mock Gemini multi-turn Room & Department Architect chat drafting `context`/`rules`/`goals`/`starter_positions` + 3 ideal employees, idempotent `POST /api/v1/org/architect/apply` creating the department, placing the HQ room, and auto-hiring staff across both new and existing departments, idempotent provisioning of human executives Andrew — CEO, Jeff — Director of User Experience and Design, and Branden — CFO, profile attribute editing, `.md` blueprint round-trip export/import with `employee_type: human`, and Desk static asset delivery for `/static/hq/org-architect.js`).
- **Bundle link & JSON check**: `.venv/bin/python scripts/check_bundle.py` → `Bundle checks passed`.
- **Master Consultant heuristic scan**: `.venv/bin/python -m company.consultant` → 0 findings.
- **JavaScript syntax & Companion PWA build**: `node --check assets/hq/org-architect.js assets/hq/app-pages.js assets/hq/world-3d.js` passed; `npm --prefix companion run build` (version lockstep **0.4.6**) built cleanly (`16` precached entries).
- **Alembic head**: remains at `0032_worker_sprite_images` (no schema change required).

## 0.4.4 · 2026-12-28

- **716 unit & integration tests pass** via `PYTHONPATH=. python -m unittest discover -s tests` on Python 3.14.3 (including new `tests/test_app_shell.py` covering ADR-093 script load order, Advanced tool DOM IDs, legacy `#anchor` routes, v0.4.3 Boardroom/Audio/Wizard/Kickoff/OTA/Desktop integrations, net-spend/task-count/audio/dialog-mount/SSE-unload regressions; updated `tests/test_companion_api.py`; and expanded `tests/test_desktop_local_auth.py` verifying prompt `ManagedServer.stop()` with an active `/api/v1/events/stream` SSE client, clean SQLite closure, and thread-safe Tk teardown in `desktop_launcher.py` & `api_manager_app.py`).
- **Bundle link & JSON check**: `python scripts/check_bundle.py` → `Bundle checks passed`.
- **Master Consultant heuristic scan**: `PYTHONPATH=. python -m company.consultant --root .` → 0 findings.
- **JavaScript syntax & Companion PWA build**: `node --check assets/hq/*.js` passed; `npm --prefix companion run build` (version lockstep **0.4.4**) built cleanly (`16` precached entries) and `npx --no-install tsx scripts/check-url-state.mts` passed (`13/13`).
- **Real Headless Chrome CDP E2E (`117/117` checks across `77` views)**:
  - Exercised all 32 redesigned screens: Desk `01–24` + all `23` Advanced panels + narrow `900×800` viewport + `23 First open` (fresh DB) + `32 Sign in with fs-tech.io` (`fstech_auth_enabled`) + Companion Phone `25–31` at `390×844` and `360×800` via live `/api/v1/remote-access/redeem` pairing.
  - Verified interactive Desk flows: Office 3D/Plan/List/Room/Change-rooms, Boardroom open/hide, Sound toggle, Voices popover, Sprite Studio open/close (`giveBack(host)` preserves `#hq-stage`), Talk dialog, Project Wizard open/Escape, Check deliverable & Finished pieces, Phone QR rendering, Global search, net spend (`$17.40` across Today/Money/Goals/Phone), and queued-task counting (`1 of 3`).
  - Confirmed **`0px`** horizontal overflow across all desktop & mobile viewports, **`0`** uncaught exceptions, **`0`** console errors, and **`0`** HTTP `≥ 400` responses; screenshots visually inspected.
- **Remaining manual verification**: live `fs-tech.io` SSO round-trip, physical phone Web Push delivery, and live paid AI provider inference.

## 0.4.3 · 2026-12-23

- **702 unit & integration tests pass** via `.venv/bin/python -m unittest discover -s tests` on Python 3.14.3 in `.venv` (including new `tests/test_hq_audio_and_voices.py` verifying 3D Campus audio controls, `/static/hq/hq-audio.js` bundle delivery, and `node --check` syntax validation across all updated HQ JS modules).
- **Bundle link & JSON check**: `.venv/bin/python scripts/check_bundle.py` → `Bundle checks passed`.
- **Master Consultant heuristic scan**: `.venv/bin/python -m company.consultant` → 0 findings.
- **Companion PWA build**: `npm --prefix companion run build` (version lockstep **0.4.3**) built cleanly (`16` precached entries).
- **Real Headless Chromium Playwright E2E (`e2e_v043_audio_voices.mjs`)** against live `ManagedServer` + loopback mock Gemini server + multi-voice system `SpeechSynthesis` roster:
  - Verified **Mute / Unmute button (`#hq-audio-toggle`)** directly inside the 3D Campus HUD toggles cleanly (`🔊 Sound On` ↔ `🔇 Muted`), persists state, and strictly silences SFX and speech when muted.
  - Verified **Campus Audio & Voices Mixer (`#hq-audio-popover`)** assigns **6 distinct register-matched voices across 6 staffed employees** (zero collisions), supports SFX/Voice toggles, master volume, skip/stop controls, and per-employee **▶ Test** voice playback.
  - Verified **Worker Action SFX** (`footstep`, `typing`, `seat_arrive`, `meeting_chime`, `deliverable`, `qc_pass`, `hire_fanfare`, `chat_pop`, `ui_click`) fire cleanly on confirmed 3D worker animations and SSE events.
  - Verified **Real-Time Multi-Voice Boardroom Conversation**: 3 employees (`Marcus Lin`, `Nadia Kowalczyk`, `Priya Nair`) spoke their live turns sequentially in 3 distinct register-matched voices (`Rishi`, `Tessa`, `Karen`) with Markdown stripped cleanly, animated 3D speaking halo rendered, and per-turn **🔊** replay working.
  - Verified **Direct 3D Employee HUD** displays the employee's voice picker + **▶ Test Voice** and speaks live AI replies aloud in that employee's unique voice (`Rishi` for `Marcus Lin`).
  - Confirmed **`0px`** horizontal overflow at desktop `1440×900` and mobile `390×844`, and **`0`** console, page, or HTTP errors (`ok: true`).

## 0.4.2 · 2026-12-23

- **700 unit & integration tests pass** via `.venv/bin/python -m unittest discover -s tests` on Python 3.14.3 in `.venv` (including 4 new comprehensive tests in `tests/test_ota_updates.py` covering SemVer 2.0 comparison, HTTPS/same-origin URL enforcement, OS platform artifact selection, full desktop OTA lifecycle with `fs-tech.io` device-code auth + `0600` token vault + SHA-256 streaming download + TOCTOU pre-install verification + automatic SQLite backup inside idempotent transactions + append-only `ota.*` audit events, tampered SHA-256/redirect/TOCTOU/Zip-Slip fail-closed defenses, hosted container `403` fail-closed enforcement on auth/download/apply, and `fs-corporation update check` CLI).
- **Live `fs-tech.io` Manifest Compatibility Check**: Ran `.venv/bin/python -m company.desktop_launcher update check` directly against live `https://fs-tech.io/api/v1/updates/fs-corporation/latest.json` and confirmed clean JSON parsing, SemVer comparison, and macOS/Windows artifact selection.
- **Bundle link & JSON check**: `.venv/bin/python scripts/check_bundle.py` → `Bundle checks passed`.
- **Master Consultant heuristic scan**: `.venv/bin/python -m company.consultant` → 0 findings.
- **JavaScript syntax & Companion PWA build**: `node --check` passed on `assets/hq/ota-ui.js`, `assets/hq/desk-features.js`, and `DESK_HTML` inline scripts; `npm --prefix companion run build` (version lockstep **0.4.2**) built cleanly.
- **Real Headless Chromium Playwright E2E (`e2e_v042_ota.mjs`)** across **BOTH** Native Desktop (`desktop_mode=True`) and Hosted Web (`desktop_mode=False`):
  - Verified automatic update check surfaces top-bar **`⬆ Update v9.9.9`** pill, clicking opens **Governance & System → Software Updates (OTA)**, **Connect via Browser Code** displays `CORP-9999`, automatic polling connects FS-Tech Vault (`andrew@fs-tech.io`) with **ZERO** token exposure in browser DOM/`localStorage`, **Download & Verify SHA-256** renders exact 64-hex **`✓ SHA-256 Verified`** card, and dry-run apply creates a real verified `company-pre-9.9.9-*.db` SQLite backup.
  - Verified Hosted Web mode deep-links `/desk#ota-updates-panel`, allows read-only **Check for Updates**, displays the **Hosted Container Deployment (Read-Only OTA Check)** notice, hides Download/Apply/Auth controls, and enforces `403` on `/api/v1/ota/download` and `/api/v1/ota/apply`.
  - Confirmed **`0px`** horizontal overflow at desktop `1440×900` and mobile `390×844`, and **`0`** console, page, or HTTP errors (`ok: true`).

## 0.4.1 · 2026-12-22

- **696 unit & integration tests pass** via `.venv/bin/python -m unittest discover -s tests` on Python 3.14.3 in `.venv` (including new `test_v041_browser_folder_upload_inline_pat_live_attendee_edit_and_run_queued` in `tests/test_v040_workflow_browser_brainstorm.py` covering multi-wave topological wizard execution across dependent tasks, `POST /api/v1/projects/{id}/run-queued`, enriched `project_detail()` readable deliverables + attached repositories, browser-picked local folder upload on hosted mode while keeping `/api/v1/local-drive/browse` strictly `403`, public GitHub URL inspection with zero token, inline `GITHUB_TOKEN` connect/disconnect with writable `0600` fallback, and live mid-meeting `update_participants`).
- **Bundle link & JSON check**: `.venv/bin/python scripts/check_bundle.py` → `Bundle checks passed`.
- **Master Consultant heuristic scan**: `.venv/bin/python -m company.consultant` → 0 findings.
- **JavaScript syntax & Companion PWA build**: `node --check` passed on all `assets/hq/*.js` and `DESK_HTML` inline scripts; `npm --prefix companion run build` (version lockstep **0.4.1**) built cleanly.
- **Exhaustive Real Headless Chromium Playwright E2E (`e2e_v041_all_features.mjs`)** across **BOTH** Native Desktop (`desktop_mode=True`) and Hosted Web (`desktop_mode=False`, simulating `fs-tech.io/corp-demo/desk`) modes against live Uvicorn + loopback mock Gemini & GitHub servers:
  - Verified **Desktop Zero-Sign-In** boot, **3-Department Multi-Wave Project Wizard** producing all 3 deliverables (`Tasks assigned to workers: 3`, `Initial deliverables produced: 3`) with QC passes, and automatic opening of the **Project Deliverables Drawer** displaying Attached Repositories, Department Dispatches, and readable Markdown deliverables.
  - Verified **Work → Repositories** always-visible `Browse Local Drive / GitHub Repos` toolbar button: **Public GitHub URL** inspection with zero token (`flask`), inline **`GITHUB_TOKEN` Connect** inside `#repo-browser-modal` surfacing private repo `andrew-fs/private-robotics-core` (`fastapi`), and **Local Folder** assignment succeeding on the first click (`Assigned to department`).
  - Verified **Brainstorming Employee Assignment**: stale open meeting cleanly closed via `+ End & New Brainstorming`, `Clear` button stays `0 / 6` (zero snap-back), search filter + manual 3-employee selection works, private GitHub repo attached, live mid-meeting `Edit Attendees` adds a 4th employee (`Renata Osei`), CEO interjection + `Synthesize Plan & Dependencies` + editable `$ USD` budget sidebar + `Send to Pending Decisions` + 1-click `Approve & Start Project` launches project `#03` with unclipped buttons.
  - Verified **Hosted Web Mode (`desktop_mode=False`)**: server-side `/api/v1/local-drive/browse` strictly fails closed (`403`), browser `webkitdirectory` folder upload attaches `my-hosted-folder` (filtering `.env` secrets) cleanly, and Project Wizard executes all 2 multi-wave deliverables.
  - Confirmed **`0px`** horizontal overflow at desktop `1440×900` and mobile `390×844`, and **`0`** console, page, or HTTP errors (`ok: true`).

## 0.4.0 · 2026-12-22

- **695 unit & integration tests pass** via `.venv/bin/python -m unittest discover -s tests` on Python 3.14.3 in `.venv` (including 4 new comprehensive tests in `tests/test_v040_workflow_browser_brainstorm.py` covering Project Wizard full dependency fulfillment + onboarding certification + active worker execution + SHA-256 deliverables + independent QC, owner-authorized Local Drive browsing + hosted fail-closed `403` enforcement, GitHub PAT private/public repository listing & dependency inspection without GitHub App, and project-optional Collaborative Brainstorming with live CEO interjections, editable Meeting Summary Sidebar budgets, 1-click sidebar approval, and CEO Pending Decisions Inbox approval).
- **Bundle link & JSON check**: `.venv/bin/python scripts/check_bundle.py` → `Bundle checks passed`.
- **Master Consultant heuristic scan**: `.venv/bin/python -m company.consultant` → 0 findings.
- **JavaScript syntax & Companion PWA build**: `node --check` passed on all `assets/hq/*.js` (including new `assets/hq/repo-browser.js`) and `DESK_HTML` inline scripts; `npm --prefix companion run build` (version lockstep **0.4.0**) built cleanly (`16` precached entries).
- **Real Headless Chromium E2E (`e2e_v040_full.mjs`)** against live `ManagedServer` (native zero-sign-in desktop mode) + loopback mock Gemini & mock GitHub PAT servers:
  - Verified **Local Drive Browser** (`#repo-browser-modal`) browsing directories, inspecting a non-Git project folder, and parsing `package.json` dependencies (`express`, `zod`, `sqlite3`, `vitest`).
  - Verified **GitHub PAT Private Repo Browser** listing private repo `andrew-fs/private-robotics-core` (`GITHUB · PRIVATE`), parsing `requirements.txt` dependencies (`fastapi`, `httpx`, `pydantic`, `numpy`), and offering `Pull / Clone to Local Drive` with zero GitHub App setup.
  - Verified **Project Wizard** fulfilling all dependencies (auto-staffing vacant leads, certifying onboarding via official HR review, amending scoped policy grants, attaching the local folder without modifying it), transitioning dispatches to `assigned`, executing live AI worker deliverables with SHA-256 hashes, and passing independent QC.
  - Verified **Collaborative Brainstorming Meeting** (project-optional, multi-employee checkboxes, live CEO interjection, live right-hand **Meeting Summary & Dependencies Sidebar** with editable `$ USD` budgets, **Send to Pending Decisions**, and 1-click **✓ Approve & Start Project** from the Decisions Inbox advancing Projects `01 → 02` and Pending Decisions `01 → 00`).
  - Confirmed **`0px`** horizontal overflow at desktop `1440×900` and mobile `390×844`, and **`0`** console, page, or HTTP errors.

## 0.3.99 · 2026-12-22

- **691 unit & integration tests pass** via `.venv/bin/python -m unittest discover -s tests` on Python 3.14.3 in `.venv` (including 4 new tests in `tests/test_desktop_local_auth.py` covering zero-sign-in loopback desktop session cookies, immediate API Manager key detection, unauthenticated raw API `401` enforcement, `Sec-Fetch-Site` / `Origin` CSRF `403` protection, anti-proxy `X-Forwarded-*` fail-closed denial, owner token rotation invalidation, hosted/`fs-tech.io` non-issuance, and real `ManagedServer` + `ApiManagerBackend` end-to-end verification).
- **Bundle link & JSON check**: `.venv/bin/python scripts/check_bundle.py` → `Bundle checks passed`.
- **Master Consultant heuristic scan**: `.venv/bin/python -m company.consultant` → 0 findings.
- **JavaScript syntax & Companion PWA build**: `node --check` passed on `assets/hq/desk-features.js` and `DESK_HTML` inline script; `npm --prefix companion run build` (version lockstep **0.3.99**) built cleanly.
- **Real Headless Chromium E2E (`e2e_v0399_desktop_zero_signin.mjs`)** against live `ManagedServer` + `ApiManagerBackend` with empty `localStorage` and zero cookies:
  - Verified `/desk` boots immediately as **`Local Desktop · Owner`** with `#fstech-auth-overlay` hidden, `#owner-token-row` hidden, `localStorage.ownerToken === null`, `#ceo-keys-pill` displaying **`API Keys: GEMINI_API_KEY`**, Auto-Launch Studio displaying **`Connected: gemini → google-gemini`**, all owner controls enabled, SSE live stream connected, and **`0`** console, page, or HTTP errors.

## 0.3.98 · 2026-12-22

- **687 unit & integration tests pass** via `.venv/bin/python -m unittest discover -s tests` on Python 3.14.3 in `.venv` (including new `tests/test_v0398_enhancements.py` covering Gemini 404 retired-model recovery + replacement-hint parsing, Boardroom multi-provider failover, persisted 4×4 hallway default floorplan & legacy starter auto-upgrade, 5-step Project Wizard preflight + launch, event-backed Office Metrics honesty, and Custom Department Builder charter + acyclic chain of command + auto-placed 3D room).
- **Bundle link & JSON check**: `.venv/bin/python scripts/check_bundle.py` → `Bundle checks passed`.
- **Master Consultant heuristic scan**: `.venv/bin/python -m company.consultant` → 0 findings.
- **JavaScript syntax & Companion PWA build**: `node --check` passed on all `/static/hq/*.js` bundles and Desk inline scripts; `npm --prefix companion run build` (version lockstep **0.3.98**) built cleanly.
- **Full Headless Chromium E2E (`e2e_v0398_full.mjs`)** against live Uvicorn + loopback mock Gemini server simulating Google's exact HTTP 404 retirement response (`models/gemini-2.5-pro` → `models/gemini-3.8-flash`):
  - Default **4×4 Hallway HQ** rendered with **#hq-edit-sidebar hidden by default** (`sidebarInitiallyHidden: true`), opening cleanly on `Edit Campus` click (`sidebarNowOpen: true`) and rendering employees seated in desk chairs and around the 6-seat Conference Room table during meetings.
  - **5-Step Project & Proposal Wizard** (`Basics → Dependencies → Budgets → Tasks → Review`) completed end-to-end with live preflight checks, policy amendment, budget validation, and project + task creation.
  - **Universal Field Hover Info Popups** (`?` badges + hover/focus/tap popovers) displayed descriptions and clickable fill-in examples across Desk forms.
  - **Boardroom Discussion** automatically recovered from simulated `gemini-2.5-pro` HTTP 404 → `gemini-3.8-flash` (`geminiCalls: ["gemini-2.5-pro", "gemini-3.8-flash"]`) with attendees walking through hallways and seating around the Conference table.
  - **Office Metrics Dashboard** rendered Overall, Per-Department, and Individual `Harmony`, `Efficiency`, `Quality`, `Readiness`, and `Health Index` scores strictly from confirmed persisted events (`Baseline` when no events exist), wired to top Command Bar clickable pills.
  - **Custom Department Builder** created a custom department with `context`, `rules`, `goals`, acyclic `chain_of_command`, live Org Tree preview, accent color, starter roles, and auto-placed 3D campus room.
  - Confirmed **`0px`** horizontal overflow at desktop `1440×900` and mobile `390×844`, and **`0`** console, page, or unexpected HTTP errors.

## 0.3.96 · 2026-12-22

- All 670 tests passed with `.venv/bin/python -m unittest discover -s tests -v`. New coverage includes meeting authority, project data classification, stale turns, replay, pause, billing, task ID stability and corridor routes.
- The bundle checker passed. The offline Master Consultant heuristic returned zero findings. Node syntax checks and the Companion production build passed.
- Chromium exercised the CEO and read-only observer against local Uvicorn with a loopback Gemini fixture. The observer received the first turn during the meeting, all four speakers in order and the closed transcript after reload. The Desk queued a task, submitted a department dispatch, created a cross-department request, prefilled its meeting agenda and saved a sprite. Seven tab groups and their sub-tabs had no page overflow at widths of 1440, 1280, 390 and 360 pixels. The final integrated scenario logged no page, console or HTTP errors.
- Checked the four desktop installer hashes. Verified both app signatures on the mounted DMG and bootstrapped the packaged Python runtime with 14 rooms. Checked package payload names, Windows Setup format, portable ZIP integrity and embedded app source against the checkout. Windows execution, Apple notarization and live billed model calls were outside these checks.
- Release downloads use the [authenticated vault](https://fs-tech.io/account?tab=downloads). Match the seven file hashes against the [update manifest](https://fs-tech.io/api/v1/updates/fs-corporation/latest.json) for the same release. The source ZIP comes from the Git commit recorded in its archive comment.

Updated 2026-12-21 for **0.3.95** (Self-Healing Department Seats for Quick Hire, `Quick Hire All
Available Seats` Minimum Operating Staffing, and Raster PNG/ICO Web-App Shortcut Icons: ADR-084;
Alembic head `0031_recruiting_and_interactions`).

## Verified in this workspace (0.3.95)

- **666 unit & integration tests pass** via `.venv/bin/python -m unittest discover -s tests` on
  Python 3.14.3 in `.venv` (including new `test_quick_hire_succeeds_even_when_department_seats_missing_and_bootstrap_heals`
  and `test_quick_hire_all_available_seats_picks_best_existing_and_generates_remaining_operating_heads`
  in `tests/test_recruiting_and_usd_limits.py`).
- **Headless Chromium E2E (`e2e_v0395_quick_hire_all.mjs`)** against live Uvicorn + loopback mock
  Gemini server with intentionally wiped `department_seats`:
  - Verified Quick Hire of an existing candidate succeeds `200 OK` (no `Seat missing` error).
  - Clicked **`Quick Hire All Available Seats (13)`** in CEO Desk Recruiting Office → hired the
    remaining 13 best Department Heads → button transitioned to **`All 14 Operating Seats Filled ✓`**
    and 3D HQ showed **14/14 departments staffed (`14 staff`)**, with `0` console/page/HTTP errors.
- **Bundle link & JSON check**: `.venv/bin/python scripts/check_bundle.py` → `Bundle checks passed`.
- **Master Consultant heuristic scan**: `.venv/bin/python -m company.consultant` → 0 findings.
- **Companion PWA build**: `npm --prefix companion run build` (version lockstep **0.3.95**) → clean
  production bundle with 16 precached entries including raster PNG/ICO app icons.

Updated 2026-12-21 for **0.3.94** (AI Recruiting Multi-Provider Failover & Stable-Model Ranking,
Bottom Sitemap Footer, Standalone Mobile Web-App PWA UX & 3D Pinch-to-Zoom: ADR-083; Alembic head
`0031_recruiting_and_interactions`).

## Verified in this workspace (0.3.94)

- **664 unit & integration tests pass** via `.venv/bin/python -m unittest discover -s tests` on
  Python 3.14.3 in `.venv` (including new failover, 429→200 recovery, all-429 non-500 mapping,
  bottom sitemap footer DOM ordering, and `/desk-manifest.webmanifest` tests in
  `tests/test_recruiting_and_usd_limits.py`).
- **Desktop (`1440×900`, `1280×800`) + Mobile (`390×844`, `360×800`) Headless Chromium E2E
  (`e2e_v0394_desktop_mobile.mjs`)** against live Uvicorn + loopback mock Gemini server returning
  HTTP 429 on `gemini-2.5-pro`:
  - Confirmed `#sidebar` (`Home · Work · People · Money · More`) renders at the bottom of the page
    (`sidebarTop >= mainBottom`) on both desktop and mobile, and clicking `#sidebar a[href="#recruiting-office"]`
    switches tabs and scrolls smoothly to top.
  - Confirmed AI Recruiting Office ranks stable `google-gemini` ahead of preview `google-gemini-3-pro`,
    automatically fails over on HTTP 429 from `gemini-2.5-pro` → `gemini-2.5-flash`, and generates
    2 applicants (`200 OK`, `0` HTTP 500s).
  - Confirmed **`0px`** horizontal overflow across all 6 workspace tabs at `1440×900`, `1280×800`,
    `390×844`, and `360×800`, compact 3-up mobile KPI row, horizontally scrollable 3D toolbar, and
    **`0`** console/page/HTTP errors.
- **Bundle link & JSON check**: `.venv/bin/python scripts/check_bundle.py` → `Bundle checks passed`.
- **Master Consultant heuristic scan**: `.venv/bin/python -m company.consultant` → 0 findings.
- **Companion PWA build**: `npm --prefix companion run build` (`tsc` + Vite 6 + Workbox `generateSW`,
  version lockstep **0.3.94**) → clean production bundle (`dist/sw.js`, 7 precache entries).

Updated 2026-12-21 for **0.3.93** (AI Recruiting Office, Simple Per-Connection `$ USD` API Usage
Limits, Organized Tab-Grouped CEO Desk, Enhanced Resizable / Full-Screen Interactive 3D HQ with
Room Zoom, Live Meetings & Direct Employee AI Interaction, Native `fs-tech.io` SSO: ADR-081 &
ADR-082; Alembic head `0031_recruiting_and_interactions`).

## Verified in this workspace (0.3.93)

- **662 unit & integration tests pass** via `.venv/bin/python -m unittest discover -s tests`
  on Python 3.14.3 in `.venv` (including `tests/test_recruiting_and_usd_limits.py` and
  `tests/test_fstech_auth.py`).
- **Alembic migration `0031_recruiting_and_interactions`**: verified clean upgrade on file-backed
  SQLite DB creating `recruiting_candidates` and `employee_interactions`.
- **Full Headless Chromium E2E (`e2e_v0393_full.mjs`)** against live Uvicorn + loopback mock Gemini
  `v1beta` server at `1440×900` and `1280×800`:
  - Organized default `HQ 3D Campus` tab (`1320px` scroll height, `0px` overflow) and every grouped
    tab + sub-tab (`0px` horizontal overflow).
  - Simple `$ USD` per-connection API spend limits (`$25.00` saved & rendered; backend `$0.50` cap
    verified fail-closed `403` on 2nd call and unlocked at `$5.00`).
  - AI Recruiting Office: auto-selected best active model (`gemini-2.5-pro`), generated 2 applicants,
    customized Name (`Nova Vance`), Traits, Skills, and 3D Sprite appearance, saved, and hired live
    into Engineering (`engineering:CTO`).
  - Resizable & Full-Screen 3D HQ: `Compact` (`400px`) → `Theater` (`684px`) → `Full Screen`
    (`1440×900`), zoomed into Engineering room showing confirmed Live Meeting (`Q4 Architecture Sync`)
    and `Nova Vance`, clicked `Nova Vance` inside 3D HUD and exchanged live AI message with 3D speech
    bubble & persisted transcript.
  - Read-only fail-closed check (Recruiting Generate disabled), Companion PWA clean load, **`0`**
    console errors, **`0`** page errors, **`0`** HTTP 4xx/5xx responses.
- **Bundle link & JSON check**: `.venv/bin/python scripts/check_bundle.py` → `Bundle checks passed`.
- **Master Consultant heuristic scan**: `.venv/bin/python -m company.consultant` → 0 findings.
- **Companion PWA build**: `npm --prefix companion run build` (`tsc` + Vite 6 + Workbox `generateSW`,
  version lockstep **0.3.93**) → clean production bundle (`dist/sw.js`, 7 precache entries).

Updated 2026-12-19 for **0.3.92** (Interactive 3D Corporate Headquarters Campus, Paramount CEO
Dashboard Overhaul & Full Documented Feature Parity, End-to-End Gemini `v1beta` Chain Hardening,
API-Gated Auto-Generate Workforce & Full Workflow, Full 20-Group Playwright/Chromium UX Audit &
Refinement Pass, Layered Sprites, Audit Closure, Desktop Installers, Universal Agent API Routing,
and Native API Manager: ADR-074 through ADR-080; no Alembic).

## Verified in this workspace (0.3.92)

- **654 unit & integration tests pass** via `.venv/bin/python -m unittest discover -s tests`
  on Python 3.14.3 in `.venv` (including `tests/test_gemini_chain_and_auto_workflow.py`,
  `tests/test_desk_paramount_upgrade.py`, `tests/test_hq_world_graphics.py`,
  `tests/test_owner_followups.py`, `tests/test_full_e2e.py`, `tests/test_installers.py`,
  `tests/test_agent_routing_and_settings.py`, `tests/test_api_manager.py`, and
  `tests/test_url_state_behavior.py`).
- **End-to-End Gemini `v1beta` Chain & API-Gated Auto-Workforce / Full Workflow (ADR-080)**:
  - Verified against a loopback mock Gemini `v1beta` HTTP server (`tests/test_gemini_chain_and_auto_workflow.py`
    + live Chromium E2E): Gemini 3 `thinkingLevel` `maxOutputTokens` headroom (`HIGH >= 8192`),
    `responseMimeType: application/json`, `systemInstruction`, `thought: true` part filtering,
    `usageMetadata` + `thoughtsTokenCount` billing into `billed_costs`, `promptFeedback.blockReason`
    error handling, `dispatch_recommend` preferring configured/assigned Gemini ahead of unconfigured
    placeholders, isolated `worker.py` gateway-mediated `invoke_model`, `scripts/verify_model_provider.py`
    exit 0 with Gemini-only config, and value-tracked `local_secrets.py` vault sync.
  - Verified strict fail-closed gating when no API key/local model is connected (`403` on
    `POST /api/v1/company/auto-generate-workforce` & `POST /api/v1/company/auto-generate-workflow`,
    disabled buttons in Desk Auto-Launch Studio), automatic hot-reload unlocking upon saving
    `GEMINI_API_KEY` to `<data_dir>/secrets.env`, idempotent 14-department / 16-employee / 16-sprite
    workforce generation, live software workflow execution (planning + dispatches + cross-dept arc +
    Gemini deliverables + SHA-256 artifacts + independent QC pass), and honest ESP32 hardware skill
    gating without bypassing certification.
- **Exhaustive 20-Group Full-UX Headless Chromium E2E & Refinement Pass (ADR-080)**:
  - Exercised every interactive surface across `/welcome` and `/desk` against a live Uvicorn +
    loopback mock Gemini `v1beta` server: **20/20 passed**, **`0`** console errors, **`0`** uncaught
    JS exceptions, **`0`** HTTP 4xx/5xx responses, **`0px`** horizontal overflow, **`0`** pairwise
    DOM overlaps, and **`0`** clipped buttons across all 12 viewport×tab combinations (`1440×900`
    and `1280×800` × `All/Home/Work/People/Money/More`).
  - Verified real fixes surfaced during the E2E pass: `#esc-kind` enum alignment (`escalation`,
    `approval_needed`, `feedback`), `#wh-url` required HTTPS origin validation, `/favicon.ico` SVG
    endpoint, live API-connection refresh on key sync & window focus, parallel `loadFinance()` +
    `refreshExtraPanels()`, `align-items: start` on accordion grids, active-first Token Telemetry
    sorting, unclipped `1280px` workflow domain selector, and elevated 3D Orbit framing.
- **Rebuilt Desktop Installers (`dist/installers/SHA256SUMS.txt` 4/4 OK)**:
  - `FS-Corporation-0.3.92-macOS-arm64.dmg` (50.59 MB) & `.pkg` (32.31 MB): deep codesign verified
    on both `FS-Corporation.app` and `API Manager.app`, distinct `FS-Corporation.icns` vs
    `API-Manager.icns` verified, and clean `env -i` bundled CPython 3.12 smoke test passed (fail-closed
    no-key check → vault `GEMINI_API_KEY` detection → 16-employee Gemini workforce generation).
  - `FS-Corporation-0.3.92-Windows-x64-Setup.exe` (18.43 MB) & `Portable.zip` (28.74 MB) verified
    via SHA-256 manifest. Live Windows 10/11 execution remains a smoke check on a Windows host.
- **Bundle link & JSON check**: `.venv/bin/python scripts/check_bundle.py` → `Bundle checks passed`.
- **Master Consultant heuristic scan**: `.venv/bin/python -m company.consultant` → 0 findings.
- **Companion PWA build**: `cd companion && npm run build` (`tsc` + Vite 6 + Workbox `generateSW`,
  version lockstep **0.3.92**) → clean production bundle (`dist/sw.js`, 7 precache entries).
- **Full-stack live HTTP E2E (`tests/test_full_e2e.py`)**: live Uvicorn server + Alembic file DB +
  full governance, floorplan, sprite customization, project/task/QC/accept, refund + CSV import,
  allowlisted study URL, consultant review cooldown, SSE streaming, pairing redemption, and
  process-restart persistence verified.
- **Live Headless Chromium Visual & Automated DOM Overlap Audit (ADR-079)**:
  - Verified `/desk` against a populated live Uvicorn server (14 starter rooms, 4 hired staff with
    custom layered + neutral sprites, Software + Hardware ESP32 projects, active cross-department
    arcs & owner escalations, Policy v2→v3 diff + delegation, billed token telemetry, and active
    `GEMINI_API_KEY` vault auto-assignment) at BOTH **`1440×900`** and **`1280×800`**:
    - Horizontal overflow: **`0px`** at `1440×900` and **`0px`** at `1280×800`.
    - Pairwise visible DOM element/label/control overlaps across all sections: **`0`** at `1440×900`
      and **`0`** at `1280×800`; **`0`** stretched checkboxes; **`0`** console/page errors.
    - Interactive 3D Corporate Campus (`#hq-3d-canvas`, `1112×574` at 1440px / `952×574` at 1280px,
      >9,200 active painted pixel samples): verified Cosmic, Dusk, and Blueprint 3D themes, Orbit
      & Low-angle camera presets, mouse orbit drag, smart room-centroid auto-framing, non-overlapping
      floating glass labels with leader lines, Isometric collision-free badges, Engineering Room
      Inspector + Marcus Lin Sprite Studio side-by-side split, Policy Diff drawer, Hardware ESP32
      Skill Readiness drawer (`esp32-idf`, `esp32-peripherals`), People Development drawer with
      real sprite portraits, Token Budget telemetry (`18,450` tokens / `$2.75`), 1280px Role Routing
      Matrix alignment, and live Operations Pause → Resume toggle.
- **Native Desktop API Manager, Local API Key Vault, Thinking Levels & Current Gemini API (ADR-078)**:
  - Verified `tests/test_api_manager.py`: current Google Gemini `v1beta` handling (`thinkingLevel`
    for Gemini 3+, `thinkingBudget` for Gemini 2.5 with `gemini-2.5-pro` non-zero `128` minimum
    and `maxOutputTokens` auto-bump, omitting `thinkingConfig` on Gemini 2.0/1.5, stripping
    `models/` prefix, filtering `thought: true` reasoning parts, tracking `thoughtsTokenCount`,
    `GOOGLE_API_KEY` fallback, and live `list_provider_models` discovery), owner-local `0600`
    `secrets.env` vault (`company/local_secrets.py`) masking & hot-reload with zero DB leaks,
    fail-closed global (`FS_CORP_TOKEN_BUDGET`) & per-profile `token_budget` gates,
    `GET /api/v1/model-usage`, `POST /api/v1/model-profiles/{id}/thinking`, and regression guard
    banning raw `tk.Button`/`tk.Checkbutton` across both desktop Tk windows.
  - Verified live native Tkinter GUI (`ApiManagerWindow`) on macOS using standalone CPython
    3.12.16 + Tcl/Tk 9.0 bundled inside `FS-Corporation.app` in isolated `env -i`: verified
    `clam` theme across all 13 dark styles (zero beige/white button backgrounds, zero raw
    `tk.Button`/`tk.Checkbutton`), saved `GEMINI_API_KEY` into `0600` `secrets.env` with masked
    preview (`AIza••••9012`), loaded `google-gemini-3-pro` (`gemini-3.1-pro-preview`), switched
    default model, set thinking to `high`, updated global budget to `250,000`, and confirmed raw
    secret never entered `company.db`.
- **Desktop installers (ADR-076, ADR-078 & ADR-079)** rebuilt via
  `.venv/bin/python -m packaging.build_installers` into `dist/installers/` with verified `SHA256SUMS.txt`:
  - `FS-Corporation-0.3.92-macOS-arm64.dmg` (51.74 MB) + `FS-Corporation-0.3.92-macOS-arm64.pkg`
    (32.30 MB): mounted temp copy of `.dmg`, verified `codesign --verify --deep --strict` on BOTH
    `FS-Corporation.app` (`FS-Corporation.icns`) and renamed **`API Manager.app`** (distinct
    emerald-and-gold `API-Manager.icns`, `CFBundleDisplayName='API Manager'`), and verified clean
    `env -i` CPython 3.12 live smoke (`bootstrap_starter_workspace()` 14 rooms, `/static/hq/world-3d.js`,
    `/static/hq/desk-ui.css`, `/static/hq/desk-features.js`, `/api/v1/governance`, `/api/v1/signals`).
  - `FS-Corporation-0.3.92-Windows-x64-Setup.exe` (18.42 MB, NSIS 3 Modern UI 2 PE32 GUI setup) +
    `FS-Corporation-0.3.92-Windows-x64-Portable.zip` (28.72 MB): verified `SHA256SUMS.txt`, distinct
    `FS-Corporation.ico` vs `API-Manager.ico`, `API Manager.lnk` Start Menu/Desktop shortcuts,
    bundled `app/assets/hq/{world-3d.js,desk-ui.css,desk-features.js,world-engine.js}`,
    `app/company/api_manager_app.py`, `Launch-API-Manager.vbs`, and zero POSIX `.so`/`.dylib` leaks.
    Live Windows 10/11 execution remains a smoke check on a Windows host.
- Alembic head **0030_provider_invoices** (unchanged; single linear head).

Updated 2026-09-14 for **0.3.91** (ChatDev worker native build deps: opt-in image installs
`build-essential` + cairo headers for `uv sync`/pycairo; purge toolchain after sync; keep
`libcairo2`; ADR-073; fs-dev deploy enables `FS_CORP_WORKER_CHATDEV=1`).

## Verified in this workspace (0.3.91)

- **611 unit tests pass** via `.venv/bin/python -m unittest discover -s tests`.
- Dockerfile contract: `tests/test_worker_dockerfile_chatdev.py` asserts native build deps.
- Companion version lockstep **0.3.91**; `cd companion && npm run build` OK at ship.
- Alembic head **0030_provider_invoices** (unchanged).

Updated 2026-09-14 for **0.3.90** (ChatDev-in-worker depth: opt-in Dockerfile `uv sync`
at pin; `org.fs_corporation.chatdev_deps` label; `deps_ready` on status; gateway billed
contract test; optional fail-closed smoke; ADR-072; no Alembic; no control-plane ChatDev
install).

## Verified in this workspace (0.3.90)

- **610 unit tests pass** via `.venv/bin/python -m unittest discover -s tests`.
- ChatDev worker depth contracts: `tests/test_worker_dockerfile_chatdev.py`,
  `tests/test_chatdev_adapter.py`, `tests/test_worker_chatdev_billed.py`.
- Optional smoke: `scripts/exercise_chatdev_worker_billed.py` (fail-closed without image,
  egress, or model key).
- Alembic head **0030_provider_invoices** (unchanged; no new revision).
- Companion version lockstep **0.3.90**; `cd companion && npm run build` when shipping.

Updated 2026-09-14 for **0.3.89** (work-order measurement hardening: co-commit
baseline/after with replay writes; `json_extract` list filter; denied-scope GET test;
ADR-071; no Alembic; no UI/auth change).

## Verified in this workspace (0.3.89)

- **603 unit tests pass** via `.venv/bin/python -m unittest discover -s tests`.
- Measurement hardening contracts: `tests/test_work_order_measurements.py`,
  `tests/test_desk_consultant_measurements.py`.
- Alembic head **0030_provider_invoices** (unchanged; no new revision).
- Companion version lockstep **0.3.89**; `cd companion && npm run build` when shipping.

Updated 2026-09-14 for **0.3.88** (provider invoice headers + allocations onto immutable
`billed_costs`; informational `provider_invoice_variance_cents` on finance summary;
desk `#budget` + companion Finance Browse/Manage provider group; ADR-070; Alembic
**0030_provider_invoices**; no Stripe, no auto-adjustments, no billed mutate).
Prior headline 0.3.61 retained below as historical host evidence.

## Verified in this workspace (0.3.88)

- **600 unit tests pass** via `.venv/bin/python -m unittest discover -s tests`.
- Provider invoice contracts: `tests/test_provider_invoices.py`,
  `tests/test_desk_provider_invoices.py`.
- Alembic head **0030_provider_invoices** (linear single head).
- Companion version lockstep **0.3.88**; `cd companion && npm run build` when shipping.

Updated 2026-09-14 for **0.3.87** (consultant work-order baseline/after ops measurements;
GET measurements list + detail with arithmetic deltas; desk `#consultant` + companion
Home Needs-you; ADR-069; Alembic **0029_work_order_measurements**; no invented scores).

## Verified in this workspace (0.3.87)

- **595 unit tests pass** via `.venv/bin/python -m unittest discover -s tests`.
- Measurement contracts: `tests/test_work_order_measurements.py`,
  `tests/test_desk_consultant_measurements.py`.
- Alembic head **0029_work_order_measurements** (linear single head).
- Companion version lockstep **0.3.87**; `cd companion && npm run build` when shipping.

Updated 2026-09-14 for **0.3.86** (finance open-next budget period after close; pricing
honesty on finance summary; desk + companion Open next + hint; ADR-068; no auto-rollover).

## Verified in this workspace (0.3.86)

- **587 unit tests pass** via `.venv/bin/python -m unittest discover -s tests`.
- Finance contracts: `tests/test_durable_finance.py`, `tests/test_desk_finance_open_next.py`.
- Desk session gates: prior Finance/Org/corporate gate modules unchanged.
- Companion version lockstep **0.3.86**; `cd companion && npm run build` when shipping.
- No Alembic revision in 0.3.86.

Updated 2026-09-14 for **0.3.85** (desk remaining session gates: Org write on
Activate/promotions/staffing; `project.enroll` on dispatch submit/recommend; docs honesty).

## Verified in this workspace (0.3.85)

- **576 unit tests pass** via `.venv/bin/python -m unittest discover -s tests`.
- Desk contracts: `tests/test_desk_remaining_session_gates.py` plus prior Finance/Org/corporate gate modules.
- Companion version lockstep **0.3.85**; `cd companion && npm run build` when shipping.
- No Alembic revision in 0.3.85.

Updated 2026-09-08 for **0.3.61** (remote ChatDev egress policy on claims; opt-in auto remote
placement; public `/welcome`; marketing `campaign` furniture; remote container-on-agent; P5; P4)
and Corporate HQ Phases 1–8.
Prior: 0.3.58 remote container-on-agent; 0.3.52 runtime department editing; 0.3.51 desk + companion organization/head handoff UI; 0.3.50 local-repos +
Diagnostics; 0.3.49 GitHub assign; 0.3.48 billed
cost/revenue; 0.3.47 companion PWA. Run on Python 3.14.3 in `.venv`
on macOS / Node 18.20.8. CI additionally runs Python 3.12 and 3.13
(`.github/workflows/ci.yml`).

Earlier records: 0.2.0 ZIP (2026-09-01, Python 3.12.13) and 0.3.13 cosmic-glass desk (2026-09-01).

## Verified in this workspace

- **471 unit tests pass** via `.venv/bin/python -m unittest discover -s tests`, including
  claim egress policy/coercion, allowlisted-network agent readiness, fail-closed unready egress,
  mock egress isolation, opt-in auto remote placement, public `/welcome` content and Caddy
  routing, remote claim envelopes, host-token gateway allowlisting and prior behavior.
- `python3 scripts/check_bundle.py` reaches the pre-existing nested local repository and
  fails on `local repos/service-department/README.md` → missing `./LICENSE`; no Task 7
  bundle link/config failure was reported before that point.
- Alembic revision chain is linear and single-headed: `0001_initial` through
  `0028_remote_worker_jobs`; 0.3.61 adds no migration.
- Companion **0.3.61** build completes (`generateSW`) and emits the production PWA assets.

## Verified on the fs-dev host (owner-operated, not reproducible from CI)

- Live github.com deliveries returning **200** through Tailscale Funnel at
  `https://fs-dev.tail824ab1.ts.net/api/v1/github/webhooks` for `ping`, `push`, and
  `pull_request` on `athompson36/fs-corp-comp`; host recorded `github.webhook_received`.
- Live feed poll and a live pull request from the production-slice exercise.
- Same-host container dispatch with `FS_CORP_DEFAULT_WORKER_RUNTIME=container`.

These depend on owner credentials and physical hardware. They are evidence of a past run,
not a check any clone can repeat.

## Not tested or not implemented

- Live Web Push delivery (needs owner VAPID keys).
- Phone offline smoke after `generateSW` on a physical device.
- Live remote container execution on a dedicated second host.
- Provider invoice PDF import and multi-currency billing (CSV import, allocations, and integer-cent `refund` adjustments are implemented).
- Optional photoreal raster room art packs (layered SVG architectural interiors and sprites are implemented).

## Known drift

- Root / `companion-native` Expo tree may still report transitive `npm audit` findings.
- Without `FS_CORP_MODEL_CENTS_PER_1K_TOKENS` (or profile rate), billed `amount_cents` stays 0
  while `usage_tokens` still records live usage.
- `Company()` runs Alembic on file-backed databases (0.3.43). Ephemeral `:memory:`
  databases still rely on `apply_schema` alone; that is intentional.
- A locally built `fs-corporation-worker:local` image can predate the current
  `Dockerfile.worker`. Rebuild to pick up labels and entrypoint changes.

Metrics, HQ tiles, architectural interiors, character sprites, and activity badges remain bound
to persisted state; no UI surface invents operational activity. Photoreal raster art packs
remain optional/deferred.
