# Current handoff

## 2026-12-28 · 0.4.7 (ADR-096) — Job Locked-Item Correction & Prompt Fulfillment, Hideable 3D Right-Now List, Fill All Open Positions & Investment Paper-Trading Lab (Alembic `0033`)

- **Job Locked Items, Inline Correction & Text Prompt Fulfillment (`company/job_unlock.py`, `company/core.py`, `company/auto_bootstrap.py`, `company/service.py`, `assets/hq/app-pages.js`, `companion/src/phone/Pages.tsx`):**
  - Built `inspect_project_locks()`, `list_all_locked_items()`, `fix_project_lock()`, `fulfill_job_prompt()`, `run_independent_qc_inspection()`, and `complete_and_certify_learning()`, plus fixed `Company.appoint_head()` so seating a department head automatically transitions `blocked_vacant_head` dispatches back to `queued_for_head`.
  - Fixed Desk skill certification status check (`'acquired' || 'certified'`) and CEO quality inspection dead-end (`POST /api/v1/tasks/{id}/request-qc` runs independent seated Quality Control where `inspector != producer != CEO`).
  - Added dedicated **Locked items** views (`projects/locks` and `projects/<id>/locks`) where every locked item can be edited and corrected right on the locked item page, plus a **Text Prompt** on Projects, Project detail, and Locked Items pages that fulfills all resolvable locked items in a job (while honoring R14 company pause, R18 study+certification, R19 independent QC, and R20 HR/CEO certification).
- **Hideable "Right now" List on 3D Floor Plan (`assets/hq/app-pages.js`, `assets/hq/app-shell.css`, `companion/src/phone/Pages.tsx`):**
  - Added an inline **Hide** control in the `"Right now"` card on the 3D campus overlay, a bottom-left show/hide toggle pill with live active count, and a `"Right now list"` toggle in the `View` menu, persisted in `localStorage` (`fs_office_now_hidden`; plus `fs_phone_now_hidden` on Phone Office).
- **One-Click Fill All Open Positions (`company/recruiting.py`, `company/service.py`, `assets/hq/app-pages.js`, `assets/hq/recruiting-ui.js`, `companion/src/phone/Pages.tsx`):**
  - Added `fill_all_open_positions()` (`POST /api/v1/recruiting/fill-all-open-positions`) filling every vacant department head and team/specialist position (company-wide or per-department) with optional AI generation, curated role-grounded starter fallback, and automatic auditable onboarding certification so new hires can take work immediately.
- **Investment Departments, Pure-SVG Graphs/Charts, Real-Time Trending, Paper Learning & PoC-Gated Real-Money Connectors (`company/investments.py`, `alembic/versions/0033_investments.py`, `company/schema.py`, `company/migrate.py`, `company/local_secrets.py`, `assets/hq/app-investments.js`, `assets/hq/app-money.js`, `assets/hq/furniture.js`):**
  - Added migration `0033_investments` (7 tables using integer cents & micro-units) and 1-click activation/staffing/room placement for Investment Research, Portfolio Strategy, and Investment Risk (`research-library`, `portfolio-room`, `risk-lab` furniture themes).
  - Built **Money → Investments** studio with pretend-money (`mode='paper'`) portfolio proposals, pure-SVG value trend line/area chart, asset allocation donut chart, holding performance bars, ticker price sparklines, real-time HTTPS Yahoo Finance & CoinGecko quote fetching (honest fail-closed errors offline + explicit manual/replay quotes), optional 60s auto-trend polling, paper trade execution, market learning & refinement journal, and objective Proof-of-Concept graduation gates.
  - Added fail-closed broker & crypto wallet connectors (**E*TRADE**, **Alpaca**, **Charles Schwab**, **Coinbase**, **Kraken**, **EVM Crypto Wallet**, **Solana Wallet**) storing credentials strictly in the local `0600` API Manager vault (`KNOWN_PROVIDER_KEYS`), enforcing per-order & daily `$` caps, PoC graduation, per-order owner approval, and host-level `FS_CORP_LIVE_TRADING_ENABLED=true` gate.

**Next task** — Run live HTTPS quote refresh & interactive Desk/Phone walkthrough on `fs-dev` / `https://fs-tech.io/corp-demo/desk`, and when ready after paper-trading Proof-of-Concept validation, implement the signed host OAuth session exchange for owner-chosen E*TRADE / broker / wallet sandbox accounts.

## 2026-12-28 · 0.4.6 (ADR-095) — AI Room & Department Architect Chat Agent, Ideal Employee Auto-Hire & Human Employees

- **AI Room & Department Architect Chat Agent + Auto-Hire (`company/org_architect.py`, `company/service.py`, `assets/hq/org-architect.js`, `assets/hq/app-pages.js`, `assets/hq/app-shell.css`):**
  - Added fail-closed `POST /api/v1/org/architect/chat` (`organization.write`) powered by `select_ranked_active_models()` multi-provider failover (real token & billed cost tracking, `org.architect_chat` audit event): lets the owner converse with an AI architect to draft and refine department `context`, `rules`, `goals`, `mission`, `head_title`, `room_type`, `starter_positions`, and room sizing directly into live editable builder fields, while designing 1–6 ideal employees matched to the new or existing departments.
  - Added idempotent `POST /api/v1/org/architect/apply` (`organization.write`, `org.architect_applied` audit event): transactionally creates or updates the department (with persisted `context`, `rules`, `goals`, and `starter_positions`), places the room at the chosen floorplan cell or auto-places it on the 3D HQ floorplan, and auto-hires every selected ideal employee into their appropriate department, position, and optional head seat with validated sprites and voice settings.
  - Wired the split-pane **AI Room & Department Architect** (`FSOrgArchitect.open()`) into **Office → Change rooms** (`#/office/rooms`), **People → Departments** (Add/Edit/Detail + persisted Context/Rules/Goals display), and **People → Hire** (**AI Architect Chat — Create ideal employees & auto-hire**).
- **First-Class Human Employees (`company/core.py`, `company/custom_worker.py`, `company/service.py`, `assets/hq/app-pages.js`, `assets/hq/world-3d.js`, `companion/src/phone/Pages.tsx`, `scripts/provision_human_leaders.py`):**
  - Added `employee_type` (`"human" | "ai"`) and `is_human` normalization across `hire_employee()`, `update_worker_profile()`, `employee()`, `worker_card()`, `development_roster()`, `_room_with_org()`, `room_detail()`, `POST /api/v1/employees`, `.md` blueprint import/export (`format_version: 1`), and Desk/3D HQ/Companion Phone UI (`Human` teal pill + `★` 3D nameplate accent + editable attributes on Person profiles and manual Add Person dialog).
  - Added idempotent `Company.ensure_human_employee()` and `scripts/provision_human_leaders.py` to provision **Andrew — CEO** (`human-andrew`, `executive`), **Jeff — Director of User Experience and Design** (`human-jeff`, `art`), and **Branden — CFO** (`human-branden`, `finance`) on the live `fs-dev` / `fs-tech.io` demo with editable starter attributes.
- **No Alembic revision required** (stays at `0032_worker_sprite_images`; `employee_type` / `is_human` persist in `employees.attributes` JSON).

**Next task** — Customize human leadership attributes/sprites for Andrew, Jeff, and Branden via Desk People profiles or `.md` blueprints as desired, and verify interactive native Windows installer upgrade from `0.4.5` → `0.4.6`.

## 2026-12-28 · 0.4.5 (ADR-094) — Custom Workers from Documented `.md` Blueprints + Sprite Images

- **Documented Format & Starter Template ([docs/27-custom-worker-format.md](27-custom-worker-format.md), [examples/custom-worker-template.md](../examples/custom-worker-template.md)):**
  - Defined canonical `format_version: 1` Markdown blueprint specification (YAML frontmatter + optional `# Name` and `## Sections`) covering every employee attribute: identity (`id`, `display_name`), role (`department`, `title` / `position_id`, `assign_as_head`, `additional_positions`), career (`seniority`, `career_level`), persona (`headline`, `background`, `viewpoint`, `growth_focus`, `communication_style`, `work_style`, `personality_traits`, `skills`, `strengths`, `responsibilities`, `operating_guidelines`, `decision_principles`, `tools`, `tags`, `custom_attributes`), routing (`model_profile`), voice casting (`voice.register/pitch/rate/voice_hint`), layered sprite fallback (`sprite`), initial performance `goals`, and optional custom sprite image (`PNG`/`WebP`/`JPEG`, `16–2048 px`, `<= 2 MB`).
- **Backend, Migration `0032`, API & CLI (`company/custom_worker.py`, `alembic/versions/0032_worker_sprite_images.py`, `company/schema.py`, `company/migrate.py`, `company/core.py`, `company/service.py`, `company/recruiting.py`, `company/meetings.py`, `company/__main__.py`):**
  - Added pure-Python stdlib YAML-frontmatter + Markdown parser and magic-byte PNG/WebP/JPEG validator (rejecting SVG/HTML/XML), atomic `create_custom_worker()` inside `with company.tx():` emitting `worker.custom_blueprint_created`, and round-trip `export_worker_markdown()`.
  - Added additive forward-only Alembic migration `0032_worker_sprite_images` (`worker_sprite_images` BLOB table included in SQLite `backup`/`restore`), wired `custom_image` metadata + `voice` hints into `_worker_sprite()`, `development_roster()`, `room_detail()`, `floorplan()`, `worker_card()`, 3D employee chat, and Boardroom turns (strictly subordinated to root policy).
  - Exposed 7 REST endpoints (`/api/v1/workers/blueprint/template`, `.../preview`, `POST /api/v1/workers/custom`, `GET /api/v1/workers/{id}/blueprint.md`, `GET/POST/DELETE /api/v1/workers/{id}/sprite-image`) and CLI commands (`import-worker`, `export-worker`, `worker-template`).
- **Desk, 2D/3D HQ Canvas, Voice Casting & Mobile Companion PWA (`assets/hq/sprites.js`, `world-3d.js`, `hq-audio.js`, `world-engine.js`, `app-shell.js`, `app-pages.js`, `app-shell.css`, `companion/src/api/client.ts`, `companion/src/world/SpriteAvatar.tsx`, `companion/src/phone/Pages.tsx`):**
  - Added authenticated `blob:` URL caching for custom sprite images across Desk 2D SVG, 3D Isometric Campus (depth-sorted 2.5D upright character standees), People portraits, Sprite Studio (upload/replace/remove), and Mobile Companion PWA.
  - Added **Create from `.md` + sprite** dialogs with live preview & validation on both Desk and Phone **People → Hire**, **Download `.md`** blueprint export on employee profile pages, and blueprint voice casting (`register`, `pitch`, `rate`, `voice_hint`) in `hq-audio.js`.

**Next task** — Verify interactive native Windows installer upgrade from `0.4.4` → `0.4.5` and live `fs-tech.io` SSO/push flows on physical devices when convenient.

## 2026-12-28 · 0.4.4 (ADR-093) — Full E2E Audit & Shutdown Crash Fixes

- **Closing / Shutdown Crash & Leak Fixes (`company/service.py`, `company/desktop_launcher.py`, `company/api_manager_app.py`, `assets/hq/world-engine.js`):**
  - **SSE shutdown hang & double-sleep (`company/service.py`):** Added FastAPI `lifespan` + thread-safe `app.state.signal_shutdown()` / `app.state.shutdown_flag`; updated `/api/v1/events/stream` to check `await request.is_disconnected()` and wait interruptibly on shutdown, eliminated the duplicate empty-page sleep, guarded closed-SQLite `sqlite3.ProgrammingError` / `asyncio.CancelledError`, closed `Company` cleanly in `service.main()` `finally:`, and updated `DESK_HTML` / `/desk-manifest.webmanifest` `theme-color` to `#0d0e11` (plus guarded `loadActivity()` when unauthenticated).
  - **Desktop launcher & `ManagedServer` (`company/desktop_launcher.py`):** Stored and cleanly closed `ManagedServer._company` in `_run()`'s `finally:` after `server.run()` finishes; configured `timeout_graceful_shutdown=2`; made `ManagedServer.stop()` idempotent, signalling `app.state.signal_shutdown()` so active SSE streams exit immediately (< 0.5s) with a `force_exit` fallback. Replaced unsafe background-thread `root.after()` calls in `_bg_check_ota()` with a `queue.SimpleQueue` polled on the Tk main thread, added a `closing` re-entrancy guard, `after_cancel()`, macOS `tk::mac::Quit` binding, and `tk.TclError` teardown guards.
  - **API Manager close hygiene (`company/api_manager_app.py`):** Tracked and cancelled `_refresh_after_id` and `_auto_close_after_id` in `_on_close()` with a `self._closing` guard, macOS `tk::mac::Quit` binding, and `tk.TclError` guards.
  - **Browser SSE unload cleanup (`assets/hq/world-engine.js`):** Aborted SSE fetch cleanly on `pagehide` / `beforeunload`, resumed reconnection cleanly on stream EOF, and added `credentials: 'same-origin'` on sprite saves.
- **Live Headless Chrome E2E Audit & Redesign Parity Verification (`assets/hq/app-{shell,pages}.js`, `app-shell.css`, `companion/src/phone/data.ts`):**
  - Audited all 32 redesigned screens (Desk 01–24 + all 23 Advanced panels + narrow 900px + `23 First open` + `32 Sign in with fs-tech.io` + Companion Phone 25–31 at `390×844` and `360×800` via live pairing ticket redemption) in real headless Chrome (77 views, 117 assertions, 0 console/page errors, 0 HTTP ≥ 400 responses, 0px horizontal overflow).
  - Fixed 5 real bugs uncovered during the audit and visual screenshot review:
    1. **Today net-spend sign inversion** (`assets/hq/app-pages.js`, `companion/src/phone/data.ts`): removed stray unary minus on positive `billed_adjustment_cents` so credits subtract instead of adding before `adjustments` loads (`$17.40` consistently across Today, Money, and Goals).
    2. **Queued task double-counting** (`assets/hq/app-pages.js`, `companion/src/phone/data.ts`): deduplicated `queued` tasks already returned inside `d.tasks` when combining with `p.open_queue_count`.
    3. **Dialog `giveBack()` scoping bug** (`assets/hq/app-shell.js`): scoped `giveBack(scopeHost)` so closing a dialog (such as Sprite Studio) never unmounts `#hq-stage` or page-level mounts beneath it.
    4. **Office Sound/Muted toggle** (`assets/hq/app-pages.js`): switched from nonexistent `FSHqAudio.isMuted()` to `FSHqAudio.getState().muted` with `FSHqAudio.subscribe(...)` sync.
    5. **Office heading overlap & stray `<h1>` focus ring** (`assets/hq/app-shell.css`): cleared legacy `:focus-visible` box-shadow on programmatic `<h1>` focus and constrained `.stage:not(.in-room)+.ttl` so the Office headline never overlaps `[3D | Plan | List] [Boardroom] [Change rooms]`.
- **Plain-Language App Shell Redesign Forward-Ported onto v0.4.3 (`assets/hq/app-shell.js`, `app-pages.js`, `app-money.js`, `app-shell.css`, `assets/hq/fonts/inter-latin.woff2`, `assets/hq/world-3d.js`, `assets/hq/world-engine.js`, `company/service.py`):**
  - Audited the v0.3.95 redesign archive (`fs-corporation-redesigned.zip`) against upstream `main` (`v0.4.3`, `3b69704`) and forward-ported the graphite-and-blue Inter five-place app shell (**Today · Office · Projects · People · Money + Settings**) onto `v0.4.3` on branch `feat/plain-language-redesign` without dropping any v0.3.96–v0.4.3 capability.
  - Preserved all existing `DESK_HTML` panels, DOM IDs, scope gates, and scripts in `.fs-attic` under **Settings → System → Advanced**, aligned the 3D campus cosmic palette and click routing (`FSAppOpen`), simplified the `fs-tech.io` sign-in overlay copy, and added `fs-desk-loaded` sync plus shell-aware callbacks for `__officeMetricsUi`, `__projectWizard`, and `__otaUi`.
- **v0.3.96–v0.4.3 Integration & Audit Gap Fixes (`assets/hq/app-{shell,pages,money}.js`, `app-shell.css`, `companion/src/phone/*`, `companion/src/api/client.ts`):**
  - **Boardroom & 3D Campus Audio/Voices (ADR-085/089/090/092):** Exempted `#meeting-panel:not([hidden])` and `#hq-audio-popover:not([hidden])` from the shell's `.hq-3d-hud-panel` hide rule, styled them to match graphite-and-blue, and surfaced **Boardroom**, **Sound / Muted**, and **Voices** controls directly on the Office overlay toolbar.
  - **Brainstorming Kickoff Decisions (ADR-089):** Handled `kind === "project_kickoff"` in both Desk Today (`today/kickoff/<id>` with editable `$ USD` practice budgets and `POST /api/v1/meetings/decisions/{id}/decide`) and Companion Phone Today (`decideMeetingKickoff()`).
  - **Project Wizard, Repositories, Run Queued & Deliverables (ADR-086/087/089/090):** Surfaced **Guided 5-step wizard** (`window.__projectWizard.open()`), **Repositories** (`#repository-work`), **Run queued** (`POST /api/v1/projects/{id}/run-queued`), attached repository counts, and readable `deliverable_text` / `qc_verdict` on Projects, plus themed `.wiz-modal-backdrop` / `.wiz-modal`.
  - **Office Metrics, OTA Software Updates & Desktop Zero-Sign-In (ADR-087/088/091):** Surfaced Event-Backed Office Metrics (`GET /api/v1/metrics/office`) on Projects → Goals, Software Updates (`GET /api/v1/ota/status`) in the top bar and Settings → System, mapped `#ota-updates-panel`, `#repository-work`, and `#office-metrics` in both Advanced `tools` and legacy `#anchor` routes, and updated `signedIn()` to recognize `local-desktop` / `desktop_mode` sessions cleanly.
- **Companion Phone Shell & Verification (`companion/src/phone/*`, `companion/src/App.tsx`, `companion/src/styles.css`, `companion/src/world/HqWorldView.tsx`, `tests/test_app_shell.py`, `tests/test_companion_api.py`, `tests/test_desktop_local_auth.py`):**
  - Ported the 5-tab Phone shell (`Today · Office · Projects · People · Money` + Settings gear + `#/detail?tab=...` detailed panels) while retaining v0.4.3's expanded `SpriteAvatar.tsx` catalog; added 360px touch-safe bottom-bar wrapping in `phone.css`; added regression tests for SSE shutdown, Tk teardown safety, net-spend signs, task counts, audio controls, and dialog mount scoping.
  - **Still external / manual:** live `fs-tech.io` SSO credentials round-trip (admin & read-only), physical phone Web Push delivery, live paid AI provider chat/hiring, and macOS/Windows installer + `SHA256SUMS` rebuild once approved for release.

**Next task** — Review `git diff` on branch `feat/plain-language-redesign`, commit when ready, test live `fs-tech.io` SSO / push / native desktop window close interactively on macOS & Windows, and rebuild macOS/Windows installers + `SHA256SUMS` for `v0.4.4`.

## 2026-12-23 · 0.4.3 (ADR-092)

- **3D Campus Audio Controls & Procedural Worker Action SFX (`assets/hq/hq-audio.js`, `assets/hq/world-3d.js`, `assets/hq/world-engine.js`, `assets/hq/world.css`, `company/service.py`):**
  - Added a prominent **Mute / Unmute** pill (`#hq-audio-toggle`) and **Campus Audio & Voices** mixer button/popover (`#hq-audio-mixer-btn` / `#hq-audio-popover`) directly inside `#hq-stage`'s top HUD bar (persisting `muted`, `sfx`, `voice`, `volume`, and custom voices in `localStorage`, working in normal, expanded, and Full Screen 3D modes).
  - Built procedural Web Audio API sound effects (zero external media files, cooldown-throttled, master-gain controlled) driven strictly by confirmed 3D worker animations and SSE events: `footstep` (hallway journeys), `seat_arrive` (taking a Conference Room seat), `typing` (confirmed active work/review sessions & task dispatches), `meeting_chime` / `meeting_end`, `deliverable`, `qc_pass`, `hire_fanfare`, `chat_pop`, `alert_warn`, and `ui_click`.
- **Real-Time Multi-Voice Employee Speech (`assets/hq/hq-audio.js`, `assets/hq/boardroom.js`, `assets/hq/world-3d.js`, `assets/hq/world-engine.js`):**
  - Implemented deterministic, collision-avoiding, register-aware per-employee voice casting over OS `SpeechSynthesis` voices (filtering out novelty voices and differentiating pitch/rate) so every employee speaks in their own recognizable voice.
  - Wired live real-time speech into Boardroom/Brainstorming turns (including when Boardroom panel is minimized/hidden via `hq-meeting` SSE refresh, smooth `waitUntilIdle()` turn pacing when unmuted, and per-turn **🔊** replay buttons) and Direct 3D Employee HUD interactions (with inline voice selector, **▶ Test Voice**, per-message replay, and animated 3D speaking halo + `🔊` nameplate over the active speaker).
- **Full-Height Boardroom Live Meeting Chat Layout (`assets/hq/world.css`, `assets/hq/boardroom.js`, `tests/test_hq_world_graphics.py`):**
  - Removed the `max-height: 14rem` cap on `.meet-turns-scroll` (`flex: 1 1 0%; max-height: none;`) and anchored `.meet-two-col` to `grid-template-rows: minmax(0, 1fr)` so the live meeting transcript stretches all the way to the bottom controls of `#meeting-panel` (aligned cleanly with the right sidebar actions), hides `#meeting-turns` while the new-meeting form is open, scrolls `#meeting-turns` itself to the latest live turn, and stacks cleanly without overlap below `920px`.

**Next task** — Perform native Windows x64 Setup/Portable installation & OTA upgrade verification on a clean Windows host and verify live private GitHub PAT pull/inspection against an owner-designated private repository.

## 2026-12-23 · 0.4.2 (ADR-091)

- **Over-The-Air (OTA) Update Engine & Security Boundaries (`company/ota.py`, `company/settings_catalog.py`, `company/service.py`):**
  - Built `company/ota.py` with SemVer 2.0 comparison (`parse_version`, `compare_versions`, `is_newer_version`), strict HTTPS/same-origin URL & redirect validation (plain HTTP permitted solely for loopback testing), OS platform artifact recommendation (`corp-macos-pkg`, `corp-windows-setup`, `corp-control-plane`), `0600` `<data_dir>/ota/ota-auth.json` FS-Tech Vault token store (never exposed to browser/SQLite/logs), streaming SHA-256 + exact byte-size + `X-Checksum-SHA256` verification, Zip-Slip archive extraction protection, TOCTOU pre-install SHA-256 re-verification, and safe pre-update SQLite backup (`_create_pre_update_backup()`, deadlock-safe inside `run_idempotent()` transactions).
  - Added 4 runtime settings (`FS_CORP_OTA_ENABLED`, `FS_CORP_OTA_AUTO_CHECK`, `FS_CORP_OTA_CHANNEL`, `FS_CORP_OTA_MANIFEST_URL`) and 8 control-plane routes (`/api/v1/ota/{status,check,download,apply}` and `/api/v1/ota/auth/{device/start,device/poll,login}` + `DELETE /api/v1/ota/auth`), emitting hash-chained `ota.checked`, `ota.downloaded`, `ota.applied`, and `ota.failed` audit events.
  - Hosted deployments (`desktop_mode=False`) cleanly support read-only `status` + `check` while failing closed (`403`) on Vault auth, binary download, and installer apply.
- **CEO Desk UI, Native Launcher & CLI (`assets/hq/ota-ui.js`, `assets/hq/desk-features.js`, `assets/hq/desk-ui.css`, `company/desktop_launcher.py`):**
  - Added top Command Bar notification pill (`#ceo-ota-pill`), Governance & System → **Software Updates (OTA)** panel (`#ota-updates-panel`) with hash deep-linking (`/desk#ota-updates-panel`), browser device-code pairing with live polling, direct login fallback, SHA-256 verified card, and hosted read-only banner.
  - Added background non-blocking OTA check + button in the native Tkinter Desktop Launcher window and `fs-corporation update [status|check|download|apply]` CLI subcommands.

**Next task** — Perform native Windows x64 Setup/Portable installation & OTA upgrade verification on a clean Windows host and verify live private GitHub PAT pull/inspection against an owner-designated private repository.

## 2026-12-22 · 0.4.1 (ADR-090)

- **Multi-Wave Project Wizard Execution & Auto-Opening Deliverables Drawer (`company/project_wizard.py`, `company/core.py`, `assets/hq/project-wizard.js`, `assets/hq/desk-features.js`):**
  - `launch_project_wizard()` now resolves topological dependency waves (up to 8 tasks per launch) and passes upstream deliverables into downstream dependent tasks (so Wave 2/3 dependent tasks like Quality Control execute instead of staying stuck in `queued`), strips stale `"departments"` constraints / refreshes expiring policy grants, and emits `repository.assign` via `repo_work.command("assign")`.
  - Added `POST /api/v1/projects/{project_id}/run-queued` (`run_queued_project_tasks()`) and enriched `project_detail()` with safe `deliverable_text` (matched by `hash` or `task_id` from `artifacts.storage_uri`), `qc_verdict`, and `repository_assignments`.
  - Wizard completion button (`View Project Deliverables →`) now switches to Projects and automatically opens the upgraded Project Detail Drawer displaying Attached Repositories, Department Dispatches, `▶ Run N Queued Tasks Now`, and expandable readable Markdown deliverables.
- **Effortless Brainstorming Employee Assignment & Live Mid-Meeting Editing (`company/meetings.py`, `company/core.py`, `assets/hq/boardroom.js`, `assets/hq/world.css`):**
  - Fixed the `Clear` snap-back bug (`userCustomizedAttendees`), normalized employee IDs (`emp.id || emp.employee_id`), added `#meeting-attendee-search`, added `+ End & New Brainstorming` (`close_existing: true`) to dismiss stale open meetings immediately, and added live mid-meeting `Edit Attendees` (`POST /api/v1/meetings/update_participants`, replayed cleanly into 3D HQ `activity_sessions`).
  - Tightened `.meet-two-col` / `.meet-left-col` flex sizing so `Synthesize Plan & Dependencies` and `End meeting` buttons remain 100% unclipped at all viewport sizes.
- **Universal Local Folder & GitHub Repo Assignment on BOTH Desktop and Hosted Web (`company/local_drive.py`, `company/github_pat.py`, `company/local_secrets.py`, `company/repo_gateway.py`, `assets/hq/repo-browser.js`, `assets/hq/repository-work.js`):**
  - Added browser-native `webkitdirectory` folder upload (`POST /api/v1/local-drive/upload-folder`) safely stored under `<data_dir>/uploaded-projects/<slug>` with `repo_gateway.allowed()` secret/binary filtering, allowing hosted `fs-tech.io/corp-demo/desk` users to attach local folders while keeping server-side `/api/v1/local-drive/browse` strictly `403` fail-closed.
  - Enabled direct public GitHub URL (`https://github.com/owner/repo`) inspection with ZERO token and added inline **Connect / Disconnect `GITHUB_TOKEN`** (`POST/DELETE /api/v1/github-pat/connect`) right inside `#repo-browser-modal`, with writable `<data_dir>/secrets.env` (`0600`) fallback when the host `/etc/fs-corporation/secrets.env` mount is read-only.
  - Added an always-visible `#rw-browse-top-btn` in **Work → Repositories** that auto-populates brief/criteria defaults and selects a staffed department so **Assign to department** succeeds on the first click.
- **Rate-Limit Ergonomics (`company/rate_limit.py`, `company/settings_catalog.py`, `deploy/fs-dev/docker-compose.api.yml`):**
  - Raised default `FS_CORP_RATE_LIMIT_AUTH` from `360` → `1200/min` (keeping unauthenticated limits at `60/min`) so rapid multi-tab Desk workflows and SSE refreshes never trigger spurious `429` responses.

**Next task** — Perform native Windows x64 Setup/Portable installation verification on a clean Windows host and verify live private GitHub PAT pull/inspection against an owner-designated private repository on the installed desktop build.

## 2026-12-22 · 0.4.0 (ADR-089)

- **Project Wizard Full Start-Dependency Fulfillment & Worker Execution (`company/project_wizard.py`, `company/core.py`, `assets/hq/project-wizard.js`):**
  - `preflight_project_wizard()` and `launch_project_wizard()` now evaluate and fulfill EVERY start dependency: active API Manager model routing (`auto_wire_models`), vacant department head staffing (`auto_staff_vacant_heads`), official auditable onboarding study + HR certification (`auto_certify_onboarding`), scoped non-wildcard policy grants for owner and implementing leads (`auto_add_policy_grant`), dormant department activation (`auto_activate_departments`), and optional local/GitHub PAT repo attachment.
  - Dispatches transition cleanly from `queued_for_head` → `assigned` via `assign_dispatch()`, ready root tasks execute immediately via active AI models (or offline starter fallback), SHA-256 deliverables are persisted, and independent Quality Control inspects each deliverable (`_is_qc()` now recognizes active hired/seated Quality Control staff while keeping producer != inspector strictly enforced).
- **Local Drive Project Browser — No GitHub App Required (`company/local_drive.py`, `company/repo_gateway.py`, `company/repository_work.py`, `assets/hq/repo-browser.js`):**
  - Native desktop builds (`desktop_mode=True`) can browse drives/folders, trigger the native OS folder picker, inspect tech stack & manifest dependencies (`package.json`, `pyproject.toml`, `requirements.txt`, `go.mod`, `Cargo.toml`), and attach both Git repos and plain non-Git folders (snapshotted read-only into isolated bare review repos without modifying user folders). Strictly fail-closed (`403` / `allowed: false`) on hosted/remote deployments (`fs-dev`, `fs-tech.io`) and sensitive OS/credential directories.
- **GitHub PAT Private & Public Repo Reader (`company/github_pat.py`, `company/local_secrets.py`, `company/api_manager_app.py`):**
  - Added `GITHUB_TOKEN` to API Manager's local `0600` vault with live `/user` connection testing. Owners can list private & public repos, inspect parsed project dependencies, attach private repos read-only (`source="github_pat"`), or pull/clone locally via ephemeral `GIT_CONFIG_COUNT=1` headers (never persisted to `.git/config`, SQLite, browser state, or logs).
- **Collaborative Brainstorming Meetings, Editable Summary Sidebar & Pending Decisions (`company/meetings.py`, `company/core.py`, `assets/hq/boardroom.js`, `assets/hq/desk-features.js`):**
  - Upgraded Boardroom to support 1–6 employees across any departments with optional `project_id` (`mode="brainstorm"`), optional local/GitHub repo context, and interactive mid-meeting CEO interjections (`POST /api/v1/meetings/ceo-message`).
  - Added a right-hand **Meeting Summary & Dependencies Sidebar** (`synthesize` → editable `$ USD` projected budgets & kickoff tasks → 1-click **✓ Approve & Start Project** or **Send to Pending Decisions**) and wired `project_kickoff` items into `GET /api/v1/decisions/inbox` + `POST /api/v1/meetings/decisions/{id}/decide` with inline budget editing.

**Next task** — Perform native Windows x64 Setup/Portable installation verification on a clean Windows host and verify live private GitHub PAT pull/inspection against an owner-designated private repository on the installed desktop build.

## 2026-12-22 · 0.3.99 (ADR-088)

- **Native Desktop Zero-Sign-In Loopback Session (`company/service.py`, `company/desktop_launcher.py`, `company/api_manager_app.py`, `assets/hq/desk-features.js`):**
  - Installed macOS & Windows desktop builds (`ManagedServer` in `company/desktop_launcher.py`) now enable `desktop_mode=True` strictly on direct loopback (`127.0.0.1` / `localhost` / `::1`) when `FS_CORP_FSTECH_AUTH_URL` is unset and no reverse-proxy headers are present.
  - Opening `/` or `/desk` issues an `HttpOnly; SameSite=Strict` HMAC-signed `fscorp_desktop_session` cookie bound to the owner's `token_hash` in SQLite (never exposing `owner.token` in cookies, URLs, or `localStorage`), so native desktop users never see a sign-in prompt or paste tokens.
  - Raw unauthenticated `/api/v1/*` calls still fail closed (`401`), mutating desktop-cookie requests enforce `Sec-Fetch-Site` + loopback `Origin` CSRF checks (`403`), rotating `owner.token` immediately revokes prior cookies, and hosted/remote (`fs-dev`, `fs-tech.io`, `desktop_mode=False`) deployments remain completely unaffected.
  - `ApiManagerBackend` now auto-discovers running loopback ports `8000..8005` and notifies the live control plane on `save_api_key()` / `delete_api_key()`, while CEO Desk clears stale `localStorage.ownerToken` in desktop mode and refreshes API connection/settings/recruiting automatically on focus.

**Next task** — Perform native Windows x64 Setup/Portable installation verification on a clean Windows host and confirm live protected GitHub PR delivery against an owner-designated sandbox repository.

## 2026-12-22 · 0.3.98 (ADR-087)

- **Gemini Retired-Model 404 Auto-Recovery & Boardroom Multi-Provider Failover (`company/model_provider.py`, `company/meetings.py`, `company/recruiting.py`, `company/core.py`):**
  - `_complete_gemini()` parses Google's 404 replacement hint (e.g., `models/gemini-2.5-pro` → `models/gemini-3.8-flash`) and queries live `/v1beta/models` (filtering out non-text TTS/image/transcribe variants) with a 15-minute TTL cache; starter presets default to `gemini-3.8-flash` / `gemini-3.5-flash`.
  - `company/meetings.py` now fails over cleanly across ordered policy-authorized, classification-compatible, in-budget profiles on 404/429/5xx/empty completions while staying strictly fail-closed on pause, budget, or data-classification violations.
  - Added `POST /api/v1/model-profiles/repair-retired` (`model.assign`) and CEO Desk **Repair retired models** button.
- **Default 4×4 Hallway Floorplan, 3D Seated Postures & Hidden Campus Edit Mode Sidebar (`company/core.py`, `assets/hq/campus.js`, `assets/hq/world-3d.js`, `assets/hq/world-engine.js`, `assets/hq/world.css`):**
  - `default_floorplan_for()` persists the 4×4 hallway layout (`grid_cols=4, grid_rows=4`, central 2×1 `Conference room` at `(1, 1)`); `bootstrap_starter_workspace()` safely auto-upgrades unmodified legacy 8×6 starter plans in place preserving exact room IDs while leaving custom floorplans untouched.
  - 3D employees now sit in articulated seated postures at their room desk chairs (typing/working) and walk through illuminated hallways to sit around the 6-seat central Conference Room table during active Boardroom discussions.
  - Moved Floorplan, Architect, View, Layers, Camera, Lighting & Stage Size controls into a collapsible right-hand `#hq-edit-sidebar` hidden by default when viewing live.
- **Guided 5-Step Project & Proposal Wizard (`company/project_wizard.py`, `assets/hq/project-wizard.js`):**
  - Added `POST /api/v1/projects/wizard/preflight` and idempotent `POST /api/v1/projects/wizard/launch` unifying project enrollment, policy grant coverage, dormant department activation, integer-cent team budgets, acyclic task dependency DAG validation, cross-department dependency handoffs, and optional private repo assignment into one guided 5-step modal.
- **Universal Field Hover Info Popups (`assets/hq/field-help.js`):**
  - Added accessible `?` hover/focus/tap popovers across 45+ CEO Desk text fields & textareas with descriptions and clickable fill-in examples.
- **Event-Backed Office Metrics (`company/metrics.py`, `assets/hq/metrics-ui.js`):**
  - Added `GET /api/v1/metrics/office` (`company.read`) computing Overall Office, Per-Department, and Individual `Harmony`, `Efficiency`, `Quality`, `Readiness`, and `Health Index` deterministically from confirmed persisted events/records with exact provenance counts and honest `Baseline (—)` states when zero events exist.
- **Custom Departments Builder (`company/core.py`, `company/service.py`, `company/meetings.py`, `company/repository_work.py`):**
  - Extended `create_department()` / `update_department()` and `POST/PATCH /api/v1/org/departments` with `context`, `rules`, `goals`, `chain_of_command` (acyclic parent DAG check), `accent_color`, `starter_positions`, and `auto_place_room` (versioned in `department_revisions`, injected safely as scoped task data subordinate to root policy).

**Next task** — Perform native Windows x64 Setup/Portable installation verification on a clean Windows host and confirm live protected GitHub PR delivery against an owner-designated sandbox repository.

## 2026-12-22 · 0.3.97 review build

Work → Repositories links each dispatch to private Git storage. Read [setup and recovery](08-github-cursor.md#department-repository-work) and ADR-086. State uses assignment events on schema 0031. Keep private storage and the database together. Only independent Quality inspection followed by specific owner approval permits delivery. No automatic tests run on customer code.

Run the full suite and bundle checks, then exercise proposal → completion → QC → approval → merge on a disposable local checkout. GitHub tests use a local transport and stubbed App metadata. Validate the hosted picker without writing to unassigned projects. Keep this release on its private review branch pending owner acceptance.

**Next task** — Verify protected GitHub PR delivery and branch checks using an owner-designated sandbox. Native Windows x64 installation testing remains open.

## 2026-12-22 · 0.3.96

See [guided operations and Boardroom](11-user-experience.md#boardroom-and-guided-work) and ADR-085. The API generates task IDs and projects pending queue entries. The Desk uses server-scoped options, request presets and calculated budget totals. The 3D standard plan has corridors and a central executive conference room. Both Desk and Companion support the expanded sprite catalog.

Meeting events and model usage persist per command. Watching only reads. One CEO tab advances a maximum of eight turns. Earlier speech is confined to that discussion. An interrupted sequence can be resumed or ended. Existing activity without recorded speech has no synthesized transcript. Alembic stays at 0031.

Verify with the full unittest suite, bundle checks, consultant scan, Companion production build and two authenticated browsers against a loopback provider. Verify all seven package hashes against the published manifest before treating a deployment as current. Preserve existing vault entitlements, credentials, data and unrelated services. The deployed website catalog on fs-dev differs from the older website checkout.

**Next task** — On a clean Windows x64 host, install the 0.3.96 Setup package, open CEO Desk and API Manager, then verify live observation and portable launch against the release hashes. Record Windows version and results.

## Previous handoffs

Date: 2026-12-21. Version: **0.3.95**. State: **Self-Healing Department Seats (Zero `Seat missing` Errors on Quick Hire), One-Click `Quick Hire All Available Seats` for Minimum Operating Staffing Across All Departments, Raster PNG/ICO Web-App Shortcut Icons, Rebuilt v0.3.95 Installers & Downloads Vault, and Live `fs-dev` / `fs-tech.io` Demo Updated.**

## Implemented in 0.3.95 (ADR-084)

- **Self-Healing Department Seats (`company/core.py`, `company/recruiting.py`):**
  - Added `Company.ensure_department_seat()` and updated `bootstrap_starter_workspace()` to backfill missing `department_seats` and `positions` whenever `seat_count < dept_count` or `pos_count == 0`, eliminating `Seat missing; seed catalog first` (HTTP 422) on Quick Hire and head appointments on upgraded DBs.
  - Fixed `list_openings()` to recognize `department_seats.status in {"active", "filled"}` with a `principal_id` as filled and include all non-retired departments, exposing `minimum_operating_openings`, `minimum_operating_vacant_count`, `operating_departments`, and `total_departments`.
- **Quick Hire All Available Seats (`company/recruiting.py`, `company/service.py`, `assets/hq/recruiting-ui.js`):**
  - Added fail-closed `POST /api/v1/recruiting/quick-hire-all` (`organization.write`) backed by `quick_hire_all_operating_seats()`: ranks competing existing draft applicants per vacant department head seat via `_score_candidate_for_department()`, AI-generates 1 elite Department Head per remaining vacant operating seat in batches of 5 (with multi-provider failover), activates dormant departments so all 14 departments can immediately operate, and hires every winner live into 3D HQ.
  - Added `#recruiting-quick-hire-all-btn` (`Quick Hire All Available Seats (N)`) in CEO Desk AI Recruiting Office with live count and idempotent filled state.
- **Raster PNG/ICO Web-App Shortcut Icons (`assets/icons/`, `companion/public/icons/`, `company/service.py`):**
  - Added opaque 180×180 `apple-touch-icon.png`, 192×192 & 512×512 PNGs, 32×32/48×48 favicons, and 3-size `favicon.ico` so iOS Safari, Android Chrome, and Desktop browsers save home-screen shortcuts with FS-Corporation's official crystal skyscraper icon.

## Implemented in 0.3.94 (ADR-083)

- **AI Recruiting Office Multi-Provider Failover & Clean HTTP Mapping (`company/recruiting.py`, `company/service.py`, `assets/hq/recruiting-ui.js`):**
  - Fixed live HTTP 500 Internal Server Error when preview Gemini models (`gemini-3.1-pro-preview`) hit quota exhaustion (`HTTP 429`): `_model_quality_rank()` now prioritizes stable production models (`claude-sonnet-4`, `claude-opus`, `gemini-2.5-pro`, `gpt-5`, `gpt-4.1`, `gpt-4o`, `gemini-2.5-flash`) ahead of `-preview`/`-exp` tiers.
  - Added `select_ranked_active_models()` and automatic failover across all credential-ready, non-exhausted AI connections in both `generate_candidates()` (with `max_tokens >= 3072` and Gemini `response_mime_type: application/json`) and `interact_with_employee()`.
  - Added `ProviderGenerationError` and mapped upstream `httpx.HTTPStatusError`/`httpx.HTTPError` cleanly to HTTP `429` or `502` JSON in `service.py` `run()` (never raw HTTP `500`).
  - Exposed `available_models` on `GET /api/v1/recruiting/openings` and added an optional `#recruiting-model-select` (`Auto — Best Available (Failover)`) picker in CEO Desk Recruiting Office.
- **Bottom Sitemap Footer (`company/service.py`, `assets/hq/desk-ui.css`):**
  - Relocated `#sidebar` (`Home · Work · People · Money · More` + `#desk-version`) from the top/left `<aside>` to a full-width responsive 5-column `<footer class="rail sitemap-footer" id="sidebar">` below `</main>`, giving the CEO Desk full-width workspace clarity while preserving every DOM anchor and five-domain IA test.
- **Standalone Mobile Web-App Experience (`company/service.py`, `company/rate_limit.py`, `assets/hq/desk-ui.css`, `assets/hq/world.css`, `assets/hq/world-3d.js`):**
  - Added `GET /desk-manifest.webmanifest` (`display: "standalone"`, rate-limit exempt) and mobile web-app `<meta>` tags (`viewport-fit=cover`, `apple-mobile-web-app-capable`, `mobile-web-app-capable`) to `DESK_HTML` and `WELCOME_HTML`.
  - Added responsive mobile web-app polish (`390×844` and `360×800`, `0px` horizontal overflow across all tabs): horizontally scrollable tab/toolbar strips, compact 3-up KPI row, mobile bottom-sheet `.hq-3d-hud-panel`, `100dvh` fullscreen stage, and two-finger pinch-to-zoom + pan in `assets/hq/world-3d.js`.

## Implemented in 0.3.93 (ADR-082)

- **Alembic `0031_recruiting_and_interactions` & Backend Engine (`company/recruiting.py`, `company/core.py`, `company/service.py`):**
  - Added `recruiting_candidates` and `employee_interactions` tables via `alembic/versions/0031_recruiting_and_interactions.py`.
  - Added fail-closed per-connection **Dollar Usage Limits (`$ USD`)** stored in integer minor currency units (`spend_limit_cents`; `0` = unlimited) with `POST /api/v1/model-profiles/{profile_id}/spend-limit`, enforced inside `Company.invoke_model()` (`403` once reached), and surfaced in `token_usage_summary()`, CEO Desk (`assets/hq/settings-ui.js`), Companion PWA (`companion/src/AgentRoutingPanel.tsx`), and native API Manager (`company/api_manager_app.py`).
  - Built **AI Recruiting Office** (`select_best_active_model`, `list_openings`, `list_candidates`, `generate_candidates`, `update_candidate`, `dismiss_candidate`, `hire_candidate`) gated strictly on an active AI agent API connection; validates generated sprite attributes against `config/sprite-sets.json` and transactionally hires customized applicants live into HQ rooms.
  - Built **Direct 3D Employee Interaction** (`list_employee_interactions`, `interact_with_employee`, `GET/POST /api/v1/employees/{id}/interactions|interact`) routed through the employee's assigned or best active AI model grounded strictly in confirmed room tasks, meetings, and employee traits/skills, logging real `billed_costs` and emitting `employee.interaction` events (advisory only).
  - Enriched `room_detail()` (`meetings` from confirmed `cross_department_requests` + active sessions, `recent_interactions`, staff `personality_traits`/`skills`/`work_style`) and `worker_card()` + `update_worker_profile()`.
- **Enhanced Resizable / Full-Screen Interactive 3D HQ (`assets/hq/world-3d.js`, `assets/hq/world-engine.js`, `assets/hq/world.css`):**
  - Enhanced 3D room architecture (ergonomic chairs, dual monitors, blinking server LEDs, holographic wall Kanban boards, executive conference tables, floor lamps, plants, meeting pulse rings) and articulated 3D sprite models (animated walking legs, sculpted body styles, gesturing/typing arms, eyewear/headwear/badges, floating nameplates, and animated 3D speech bubbles).
  - Added viewport size presets (`Compact` / `Standard` / `Theater` / `Full Screen` via Fullscreen API + full-viewport fallback) and drag-to-resize handle (`#hq-stage-resizer`).
  - Added in-3D-window **Room Zoom HUD** (`#hq-3d-room-hud` with confirmed live meetings, tasks, and clickable staff), **Direct Employee Interaction HUD** (`#hq-3d-worker-hud` with live AI chat, floating 3D speech bubbles, inline trait/skill editing, and Sprite Studio jump), and real-time SSE **Business Feed** (`#hq-3d-live-feed`).
- **Organized Tab-Grouped CEO Desk & Recruiting UI (`assets/hq/recruiting-ui.js`, `assets/hq/desk-features.js`, `assets/hq/desk-ui.css`, `company/service.py`):**
  - Replaced long vertical scrolling default view with 6 grouped workspace tabs (`HQ 3D Campus` default, `Recruiting & People`, `Work & Operations`, `Finance & Budgets`, `Agent APIs & Limits`, `Governance & System`, plus optional `All`) with dynamic sub-tab bars and sidebar sync while preserving all existing DOM IDs.
  - Added global `[hidden] { display: none !important; }` guard so overlays and auth pills never intercept clicks when hidden; raised default `FS_CORP_RATE_LIMIT_AUTH` to `360`/min while keeping unauthenticated limits at `60`/min.
  - Added unit/integration suite `tests/test_recruiting_and_usd_limits.py` (4/4 passing) and recorded `ADR-082`.

## Implemented in 0.3.92 (retained)

- **Interactive Corporate HQ World & Layered Sprite Engine (ADR-074):**
  - Modular `/static/hq/*` engine (`assets/hq/sprites.js`, `assets/hq/furniture.js`,
    `assets/hq/world.css`, `assets/hq/world-engine.js`) integrated into CEO Desk (`/desk`):
    depth-sorted Isometric Campus (floorplan rooms + expansion annex/fallback), high-DPI 2D
    Tactical Blueprint, keyboard-accessible List, bespoke SVG architectural room interiors for
    all 14 core room types + industry-pack rooms, layered character sprites with dashed neutral
    placeholder when unset, camera pan/zoom/fit/expand, floor switcher, layer toggles, live
    tail-primed SSE stream (`/api/v1/events/stream`) with debounced reload, cross-department
    arcs, live Floorplan Architect mode (Add/Move/Delete), and Worker Sprite Customizer Studio.
  - Companion PWA Interactive HQ World & Sprite Studio (`companion/src/world/roomArt.ts`,
    `SpriteAvatar.tsx`, `HqWorldView.tsx`) wired into `CorporatePanel` and `OrgPanel`, plus
    Finance `refund` & CSV import in `FinancePanel`.
  - Expanded `config/sprite-sets.json` to 6 validated sprite sets (`default`, `executive`,
    `engineering`, `creative`, `quality`, `operations`) exposed at `GET /api/v1/sprite-sets`.
  - Enriched `Company._room_with_org`, `headquarters()`, and `room_detail()` so floorplan rooms
    return persisted department tasks, queue, deliverables, model assignments (`models`), open
    activity, decisions, staff sprites, and integer-cent simulated/reserved costs
    (`source: "persisted_events"`).
  - Fixed pre-existing Desk wildcard `*` root-owner session lockout bug in
    `applyFinancePauseFromSession()`, and fail-closed `#default-floorplan-btn`,
    `#hq-architect-toggle`, and `#local-repo-list` Enroll buttons under `organization.write` /
    `project.enroll`.
  - Lockstepped version `0.3.92` across `company/__init__.py`, `pyproject.toml`, and
    `companion/package.json`.
- **Owner-Directed Backend Follow-Ups (ADR-075):**
  - `refund` adjustment kind in `company/finance.py` (`finance.refund` audit event, bounded by
    remaining creditable cents, immutable `billed_costs`).
  - Atomic `POST /api/v1/finance/provider-invoices/import-csv` (`company.pause` + CEO/admin).
  - Allowlisted `POST /api/v1/learning/{assignment_id}/study-url` (`intelligence.ingest`,
    fail-closed on disallowed URLs, task data only).
  - Cooldown-gated `POST /api/v1/consultant/reviews/run` (`consultant.propose` or
    `consultant.decide`).
- **Desktop Installers (ADR-076):**
  - Cross-platform desktop launcher `company/desktop_launcher.py` + arbitrary-cwd/Windows
    Alembic path fix in `company/migrate.py`.
  - Self-contained packaging pipeline (`packaging/build_icons.py`, `build_macos.py`,
    `build_windows.py`, `build_installers.py`, `windows/installer.nsi`) and `Makefile`
    `installers` target producing `dist/installers/FS-Corporation-0.3.92-macOS-arm64.{dmg,pkg}`,
    `FS-Corporation-0.3.92-Windows-x64-Setup.exe`, `FS-Corporation-0.3.92-Windows-x64-Portable.zip`,
    and `SHA256SUMS.txt`.
- **Full Settings, Config & Universal Agent API Role Assignment (ADR-077):**
  - Universal provider support in `company/model_provider.py` (OpenAI-compatible, Anthropic,
    Gemini, OpenRouter, Groq, DeepSeek, Mistral, xAI, Together, keyless local Ollama/LM Studio/vLLM,
    custom HTTPS/loopback HTTP agent, mock) with strict env-only `credential_ref` validation
    (rejects raw API keys and secret headers) and 15 provider presets.
  - Full Agent API profile CRUD (`/api/v1/model-profiles*`), versioned hierarchical Role Routing
    Matrix (`/api/v1/model-assignments*` across `company`, `department`, `position`, `employee`,
    `task`), and live routing simulator (`/api/v1/model-routing/resolve`); added `model.assign`
    to `COMPANION_SCOPES`; expanded `settings_catalog` & `secrets_status` for custom profile
    `credential_ref` env vars.
  - Full Settings & Config (`#settings`) and Agent APIs & Role Routing (`#agent-routing`) pages
    on CEO Desk (`assets/hq/settings-ui.js`) and Companion (`companion/src/AgentRoutingPanel.tsx`
    + sectioned Settings tab).
- **Native Desktop API Manager, Local API Key Vault, Thinking Levels & Current Gemini API (ADR-078):**
  - Added 5-tier `thinking_level` (`off` / `low` / `medium` / `high` / `max`) to
    `company/model_provider.py` with current Google Gemini `v1beta` handling (`thinkingLevel`
    for Gemini 3+, `thinkingBudget` for Gemini 2.5 with `gemini-2.5-pro` non-zero `128` minimum
    and `maxOutputTokens` auto-bump, omitting `thinkingConfig` on Gemini 2.0/1.5, stripping
    `models/` prefixes, filtering `thought: true` reasoning parts, tracking `thoughtsTokenCount`,
    `GOOGLE_API_KEY` fallback, and live `list_provider_models` / `test_api_key`), plus OpenAI
    `reasoning_effort`, Anthropic `thinking.budget_tokens`, and Custom Agent `thinking_level`.
  - Added owner-local `0600` API key vault (`company/local_secrets.py`, `<data_dir>/secrets.env`)
    with live hot-reload into the local FS-Corporation process and masked previews (never stored
    in SQLite, HTTP responses, browser state, or logs).
  - Added editable global `FS_CORP_TOKEN_BUDGET` (`company/settings_catalog.py`), optional
    per-profile `token_budget`, fail-closed budget enforcement in `Company.invoke_model()`,
    instant `POST /api/v1/model-profiles/{id}/thinking`, and persisted `billed_costs` token
    usage telemetry at `GET /api/v1/model-usage`, synced across CEO Desk and Companion PWA.
  - Refined native desktop utility `company/api_manager_app.py` and `company/desktop_launcher.py`
    to use `clam`-themed `ttk.Button` / `ttk.Checkbutton` / `ttk.Combobox` everywhere (eliminating
    macOS Aqua white-on-white buttons), with 4 tabs (`Models & Switcher`, `API Keys`,
    `Add / Edit Model` with inline vault key entry + live model discovery, `Token Usage & Roles`).
  - Packaged into macOS `.dmg` & `.pkg` (`FS-Corporation API Manager.app` +
    `/usr/local/bin/fs-corporation-api-manager`) and Windows `Setup.exe` & `Portable.zip`
    (`Launch-API-Manager.vbs`, `fs-corporation-api-manager.cmd`, Start Menu & Desktop shortcuts).
- **Zero-Typing Startup, Live Vault Hot-Sync & Auto-Assign (ADR-078 follow-up):**
  - `Company.bootstrap_starter_workspace()` runs idempotently on `ManagedServer.start()`,
    `company.service` `main()`, and `ApiManagerBackend._get_company()`, populating all 14
    core departments, industry packs, the 14-room Default Headquarters floorplan (even
    repairing previously created 0-room floorplans), and starter model profiles automatically
    on first launch; moved `FSWorldEngine` rendering immediately after `/api/v1/headquarters`
    in Desk `load()` so no downstream fetch can leave the floorplan blank.
  - `Company` tracks its file-backed `self.data_dir` and hot-syncs `<data_dir>/secrets.env`
    on `(mtime_ns, size)` change across `list_model_profiles()`, `secrets_status()`,
    `probe_model_profile()`, `invoke_model()`, and `active_api_keys()`, exposing masked
    `active_keys` on `GET /api/v1/model-profiles`.
  - Added `Company.auto_assign_from_active_keys()` + `POST /api/v1/model-routing/auto-assign`
    (`model.assign`), wired into CEO Desk (`#agent-routing` Active Keys banner + one-click
    Auto-assign / Re-assign all), Companion (`AgentRoutingPanel.tsx`), and native API Manager
    (auto-assigns on key save by default + header/tab **Auto-Assign Roles** buttons).
- **Paramount CEO Dashboard Quality Overhaul, Interactive 3D Campus & Full Feature Parity (ADR-079):**
  - Built zero-CDN, HiDPI, 60fps Interactive 3D Corporate Headquarters engine (`assets/hq/world-3d.js`)
    integrated as the primary `3D Campus` view in `assets/hq/world-engine.js` alongside collision-free
    `Isometric`, clipped `2D Plan`, and `List` views: 360° orbit/tilt/pan/zoom, WASD/Q/E/R controls,
    smart room-centroid auto-framing, click-to-fly-to-room animation, camera-aware cutaway glass walls,
    procedural 3D furniture across 14+ room types, articulated 3D worker sprites (and neutral wireframe
    silhouettes when unset), parabolic cross-department collaboration arcs, 3 lighting themes
    (`cosmic` / `dusk` / `blueprint`), 3 camera presets (`orbit` / `low` / `aerial`), `autoOrbit`,
    3D Architect cell placement, and AABB collision-free floating room labels with leader lines.
  - Eliminated all overlapping words/controls via `assets/hq/desk-ui.css` and inline CSS fixes
    (un-stretched checkboxes, dark glass `<select>` controls, full-width HQ when inspector panels are
    closed via `.desk-grid.has-inspector`, `36rem` stage height, responsive `1280px` & `1440px`
    Role Routing & Settings rows, and collapsible accordions for dense admin forms).
  - Surfaced all previously missing documented CEO Desk workflows in `assets/hq/desk-features.js`
    and enriched read-only endpoints (`GET /api/v1/governance`, `GET /api/v1/signals`, `domain`/
    `platform` on `_project_summary`, `employees` with sprites on `development_roster()`):
    sticky CEO Command Bar (Running/Paused toggle, Active Keys & Token Usage pills, Domain Tabs),
    structured Status/Scorecard/Finance KPI cards, actionable Decisions & Owner Escalations inboxes,
    Governance (Policy Diffs, Rollback, Propose Policy, Delegations CRUD), actionable Consultant
    proposals, full Software & Hardware Project Lifecycle drawer (Skill Readiness, Study URL,
    Certify, Queue/Dispatch/QC/Accept), Employee Development drawer (Hire, Training Schedule,
    Goals, Reviews, Performance, Career Ladder, Promotions), Facilities Expansions, Market
    Intelligence Signals CRUD + Impact Briefs, Token Budget Telemetry & Benchmarks table, and
    Remote Worker Hosts CRUD + Idempotency Prune.
- **End-to-End Gemini `v1beta` Chain, API-Gated Auto-Workforce / Full Workflow & Full-UX Refinement (ADR-080):**
  - Hardened the entire Google Gemini `v1beta` chain: `company/model_provider.py` (Gemini 3
    `thinkingLevel` `maxOutputTokens` headroom, `responseMimeType`, `systemInstruction`,
    `promptFeedback.blockReason` detection, `GEMINI_BASE_URL` override, `active_providers`),
    `company/dispatch_recommend.py` (prefers configured/assigned live profiles such as `google-gemini`
    ahead of unconfigured placeholders + structured JSON extraction), `company/worker.py` (gateway-
    mediated `invoke_model` in isolated workers), `company/local_secrets.py` (value-tracked vault sync
    preventing host-env clobber), `GET /api/v1/model/status` vault hot-sync + `?probe=true`, and
    Gemini support in `scripts/verify_model_provider.py` & `scripts/check_owner_config.py`.
  - Added fail-closed `company/auto_bootstrap.py` + `GET /api/v1/company/api-connection` +
    `POST /api/v1/company/auto-generate-workforce` + `POST /api/v1/company/auto-generate-workflow`,
    wired into CEO Desk Auto-Launch Studio (`#auto-launch-studio`) and native `API Manager`
    (`company/api_manager_app.py`). Requires an active API connection (API Manager `0600` vault,
    host env, or enabled local keyless model); idempotently staffs all 14 HQ departments with 16
    curated employees, 3D sprites, appointed heads & Gemini/provider routing; runs full governed
    software/hardware workflows (honoring policy grants, data classification boundaries, real token
    billing, SHA-256 artifacts, independent QC, and ESP32 hardware skill gates).
  - Fixed all functional & visual defects surfaced by an exhaustive 20-group headless Chromium
    Playwright-equivalent UX audit: `#esc-kind` enum mismatch, `#wh-url` required HTTPS origin,
    `/favicon.ico` SVG route, live API-connection sync from `agent-sync-keys-btn` and tab focus,
    parallel `loadFinance()` + `refreshExtraPanels()`, `align-items: start` on `.desk-accordion-grid`,
    active-first Token Telemetry sorting, unclipped `1280px` workflow selector, elevated 3D Campus
    default orbit framing, and renamed **`API Manager`** app/shortcuts with distinct emerald-and-gold
    key artwork (`API-Manager.icns`, `API-Manager.ico`).
- **Live Docker Server Deployment & Routing on `fs-dev` (`192.168.4.100` / `fs-dev.tail824ab1.ts.net`):**
  - Added multi-stage Docker API + Companion PWA build ([Dockerfile.api](../deploy/fs-dev/Dockerfile.api),
    [docker-entrypoint.sh](../deploy/fs-dev/docker-entrypoint.sh),
    [docker-compose.api.yml](../deploy/fs-dev/docker-compose.api.yml)) and updated
    [deploy_to_fs_dev.sh](../scripts/deploy_to_fs_dev.sh) to back up `/Data/fs-corporation/data/company.db`,
    merge secrets safely into `/etc/fs-corporation/secrets.env` (off `/Data` SMB share), disable legacy
    native `fs-corporation-api.service`, and run `fs-corporation-api` (`fs-corporation-api:local`)
    in Docker on host loopback `127.0.0.1:8000` with `FS_CORP_RATE_LIMIT_AUTH=600` and Docker socket
    access for isolated `--network none` worker containers (`FS_CORP_WORKER_SCRATCH_HOST`).
  - Fixed `deploy/fs-dev/Caddyfile` (`bind 192.168.4.100` for LAN HTTP/HTTPS + `:8088` `bind 127.0.0.1`
    for Tailscale Serve + `/favicon.ico` proxy), resolving Caddy's prior `:443` bind conflict with
    `tailscaled` (`100.118.234.20:443`), and configured Tailscale Serve HTTPS `:8448`
    (`https://fs-dev.tail824ab1.ts.net:8448` → `http://127.0.0.1:8088`) without disrupting existing
    services on `:443`, `:8443`–`:8447`, or `:10000`.
  - Updated `company/local_secrets.py` (`FS_CORP_SECRETS_FILE` override + LLM provider key inventory
    filtering) and `company/api_manager_app.py` (`--token-file` + remote server API key reporting).
  - Verified live on `fs-dev`: container `healthy` (v0.3.92), Caddy `active`, 200 OK across LAN
    HTTP/HTTPS (`192.168.4.100`) and Tailscale HTTPS (`https://fs-dev.tail824ab1.ts.net:8448`), live
    probes confirmed **Google Gemini `v1beta` (54 models)**, **Anthropic Claude (14 models)**, and
    **OpenAI** all live from inside the container, `container_dispatch_ready=True`, 14 HQ rooms + 3
    existing projects preserved, and zero-error live Chromium check.
- **Native `fs-tech.io` SSO Permissions & Zero-Key-Pasting CEO Desk / Companion (ADR-081):**
  - Added `company/fstech_auth.py` (`FsTechAuthClient`), `GET /api/v1/auth/mode`,
    `POST /api/v1/auth/fstech-login` (`HttpOnly` cookie `fstech_corp_session`),
    `POST /api/v1/auth/fstech-logout`, per-request `ContextVar` session resolution, and HTTP-level
    read-only write-blocking (`403`) in `company/service.py` + `company/rate_limit.py`.
  - Updated CEO Desk (`DESK_HTML`, `assets/hq/world-engine.js` SSE) and Companion PWA
    (`companion/src/api/client.ts`, `companion/src/App.tsx`) to authenticate natively via
    `fs-tech.io` permissions (`Admin` = full CEO Desk access, `Read-Only` = explore-only, `None` =
    denied) with zero pasted keys; moved `/etc/fs-corporation/{env,secrets.env}` loading into
    `deploy/fs-dev/docker-entrypoint.sh` (zero secrets in `docker inspect Config.Env`), pinned
    Compose project `name: fs-dev` in `deploy/fs-dev/docker-compose.api.yml`, and deployed live to
    `fs-dev` paired with the `https://fs-tech.io/corp-demo/desk` gateway + per-user Admin Dashboard
    controls (`Demo: Inherit / None / Read-Only / Admin`).
- **Tests:** added `tests/test_fstech_auth.py`, `tests/test_gemini_chain_and_auto_workflow.py`,
  `tests/test_desk_paramount_upgrade.py`, `tests/test_hq_world_graphics.py`,
  `tests/test_owner_followups.py`, `tests/test_full_e2e.py`, `tests/test_installers.py`,
  `tests/test_agent_routing_and_settings.py`, and `tests/test_api_manager.py`.
- ADR-074 through ADR-081 recorded in `docs/decisions.md`. No Alembic revision (`0030` unchanged).

## Verification

- `.venv/bin/python -m unittest discover -s tests` (with Node on `PATH`): **658 tests, OK**.
- `.venv/bin/python scripts/check_bundle.py`: **Bundle checks passed**.
- `.venv/bin/python -m company.consultant`: **0 findings**.
- `cd companion && npm run build`: **OK** (`tsc` + Vite 6 + Workbox `generateSW`, 7 precache entries).
- Exhaustive **20-group headless Chromium full-UX E2E audit** against live Uvicorn + loopback mock
  Gemini `v1beta` server at **`1440×900`** and **`1280×800`**: **20/20 passed**, **`0`** console
  errors, **`0`** uncaught exceptions, **`0`** HTTP 4xx/5xx responses, **`0px`** horizontal overflow,
  **`0`** pairwise DOM overlaps, **`0`** clipped buttons across all 12 viewport×tab checks.
- Rebuilt & verified installers in `dist/installers/` (`SHA256SUMS.txt` 4/4 OK):
  - `FS-Corporation-0.3.92-macOS-arm64.dmg` (50.59 MB) & `.pkg` (32.31 MB): deep codesign verified
    on both `FS-Corporation.app` (`FS-Corporation.icns`) and **`API Manager.app`** (distinct
    `API-Manager.icns`), plus clean `env -i` CPython 3.12 smoke test confirming fail-closed no-key
    gating, live `GEMINI_API_KEY` vault detection, and 16-employee Gemini workforce generation.
  - `FS-Corporation-0.3.92-Windows-x64-Setup.exe` (18.43 MB) & `Portable.zip` (28.74 MB): verified
    distinct `API-Manager.ico` & `API Manager.lnk` shortcuts, plus all ADR-080 Gemini, Auto-Launch,
    3D Campus, and native API Manager updates. Live Windows 10/11 execution remains a smoke check on
    a Windows host.
- Alembic **0030_provider_invoices** unchanged.
- Do not commit `local repos/service-department/` or `.vscode/tasks.json`.

## Historical next step for 0.3.92

Review and commit v0.3.92 locally, then optionally push and deploy to `fs-dev` via
`scripts/deploy_to_fs_dev.sh` (verify `/api/v1/health` reports `0.3.92` and live `/desk` +
Companion HQ World over HTTPS). Further optional owner-directed items: live credentials /
VAPID / dedicated second worker host, provider invoice PDF import, or photoreal raster room art.
