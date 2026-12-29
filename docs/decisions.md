# Architecture decision log

| ID | Date | Decision | Rationale / consequence |
|---|---|---|---|
| ADR-001 | 2026-09-01 | Separate company control layer from ChatDev workers | Persistent authority/state stays independent of workflow runs |
| ADR-002 | 2026-09-01 | Pin upstream commit instead of following main | Reproducible adapter and upgrade validation |
| ADR-003 | 2026-09-01 | Deliver dependency-free offline Python core | Immediate local validation without secrets or provider spend |
| ADR-004 | 2026-09-01 | Hybrid CEO default with root human authority | Supports routine delegation and strategic control |
| ADR-005 | 2026-09-01 | Bind grants and approvals in code | Role prompts are not access controls |
| ADR-006 | 2026-09-01 | Treat building as event projection | Visual state follows accepted operational results |
| ADR-007 | 2026-09-01 | Keep simulated growth separate from actual financial data | Prevent misleading revenue/spend displays |
| ADR-008 | 2026-09-01 | Git branches/workspaces instead of Cursor GUI control | Compatible with ordinary human development workflow |
| ADR-009 | 2026-09-01 | No live adapter until secure execution milestone | Avoid credentialed tools bypassing company authority |
| ADR-010 | 2026-09-01 | FastAPI + Alembic + SQLite-first control service on loopback | Aligns with ChatDev's Python stack; Alembic versions schema; SQLite remains the single-owner store; existing unittest suite stays the invariant gate. PostgreSQL is deferred until multi-worker operation. Provider SDKs are not added. |
| ADR-011 | 2026-09-01 | Hardware firmware gated on certified skills; live doc fetch fail-closed | ESP32/RPi/RockPro64 work is software-for-boards; employees study approved HTTPS metadata; learner cannot self-certify; page text is not policy. |
| ADR-012 | 2026-09-01 | Quality Control inspects product work; HR oversees training | QC is a distinct department; producer/CEO cannot inspect; acceptance requires a passing exact-hash verdict. People catalog id remains `people` with HR naming; HR or CEO certifies skills. |
| ADR-013 | 2026-09-01 | Hired employees, recurring training files, performance trends | Hire stores configurable attributes and background; pertinent skills refresh on an interval; overdue training blocks that employee; HR records goals/reviews; self-review denied. |
| ADR-014 | 2026-09-01 | Subprocess workers with parent-mediated gateway | Workers run in a spawned process without DB credentials; only gateway_check, store_artifact, execute_mock, and mock invoke_model are allowed; container runtime stays fail-closed until a worker image exists. |
| ADR-015 | 2026-09-01 | Mobile CEO companion over Tailscale | Dashboard/read APIs, owner inbox, project dispatch-brief, SSE stream, and a mobile PWA; control service may bind to tailnet IP with --allow-remote; phone is not a trust boundary. |
| ADR-016 | 2026-09-01 | Native control plane + Caddy edge on owned Debian host; Docker for workers only | fs-dev: systemd API on 127.0.0.1:8000; Caddy on 192.168.4.100; workers `--network none`; optional `FS_CORP_GATEWAY_EGRESS=worker_nic` policy-routes `fs-corp` via 192.168.4.101. |
| ADR-019 | 2026-09-02 | Gateway egress via worker NIC for API UID | Keep containers network-none; route `fs-corp` outbound through `.101` with ip rule table 101 when `FS_CORP_GATEWAY_EGRESS=worker_nic`. |
| ADR-017 | 2026-09-01 | Cosmic-restraint visual system | Owner-selected palette and glass chrome for desk + companion. Metrics and HQ tiles bind only to persisted API state. Furnished room art stays deferred. |
| ADR-018 | 2026-09-01 | QR pairing with scoped access levels | CEO desk issues one-time tickets with `read_only`, `user`, or `admin` levels. Redeem creates service principals with explicit scopes — never root owner token or `*`. `FS_CORP_PUBLIC_URL` shapes pair URLs; optional `FS_CORP_TAILSCALE_AUTHKEY` returns only on redeem. PWA cannot join kernel VPN; native shell may consume auth key later. |
| ADR-020 | 2026-09-07 | Impact briefs via HTTP, no auto-publish | List/create/correct exposed at `/api/v1/impact-briefs` and signal correct; briefs remain proposals; signal text never amends policy. |
| ADR-021 | 2026-09-07 | Signed GitHub webhook ingress as the only unauthenticated mutation | `POST /api/v1/github/webhooks` verifies HMAC `X-Hub-Signature-256` instead of a bearer token; deliveries persist for idempotency; payload content is task data, never authority. |
| ADR-022 | 2026-09-07 | Path-scoped Tailscale Funnel for webhooks only | Funnel exposes one path publicly so github.com can reach a LAN host; opt-in per host, no LAN port forwarding, no public exposure of the control API. |
| ADR-023 | 2026-09-07 | Same-host worker plane on `.101` with a soft health signal | `.101` is a second address on the control-plane host, reported as `worker_plane`; degraded state warns but never blocks dispatch, because `--network none` workers never bind it. |
| ADR-024 | 2026-09-07 | ChatDev adapter in three opt-in slices, denied in the control plane by default | Live SDK runs only inside a worker; the control plane refuses it unless `CHATDEV_ALLOW_CONTROL_PLANE` is set; the image pin is verified and surfaced through image labels. |
| ADR-025 | 2026-09-07 | Companion PWA uses generateSW + importScripts for push | Vite 6 + injectManifest hung building `src/sw.ts`; generateSW emits `dist/sw.js`; push lives in `public/sw-push.js`; Node 18 needs a crypto polyfill and Workbox development mode to avoid terser. |
| ADR-026 | 2026-09-07 | Billed cost and revenue tables separate from simulated ledger | Live invoke writes `billed_costs` with honest cents + usage_tokens; revenue via CEO `record_revenue`; status exposes separate sums (ADR-007). |
| ADR-027 | 2026-09-07 | Phone GitHub assign by address with same-owner -corp write repo | Companion pastes upstream URL; API creates/reuses `{repo}-corp`; enrolls both ids; companion-admin may act as CEO mobile for enroll/dispatch. |
| ADR-028 | 2026-09-07 | Department heads assign only through seat, grant, roster, and queue gates | Inbox reads persisted dispatches; assignment requires `work.assign` scope and queues work under the specialist's own grant; head vacancy blocks open work and cancels linked queues. |
| ADR-029 | 2026-09-07 | HQ live activity is a transactional event projection | `_event` applies a deterministic reducer after persisting each event; `started_event_id` is unique and references the audit sequence, so replay cannot invent duplicate occupancy. Sessions use persisted department rooms when available, while the Desk polls the authenticated read API and suppresses pulse animation for reduced-motion users. |
| ADR-030 | 2026-09-07 | Promotions require persisted evidence and separate HR/CEO authority | Department ladders define skills, accepted-artifact/QC thresholds, review score, and quality standards. HR or CEO captures an immutable evaluation in a pending proposal; only CEO/admin companion decides. Approval updates the employee level and missing training targets in one transaction. |
| ADR-031 | 2026-09-07 | Staffing automation stops at an approval-gated proposal | HR/CEO scans use persisted dispatch, floorplan, assignment, and training evidence with a durable cooldown and pending-key deduplication. Scans never hire. Only CEO/admin companion decisions execute a hire, and proposal approval plus employee/training creation commit or roll back together. Promotion staffing approvals remain advisory to the separate Phase 5 promotion API. |
| ADR-032 | 2026-09-07 | Industry packs instantiate divisions through a separate CEO activation gate | Packs persist complete templates. Consultant/CEO/seated heads may propose minimal or full divisions, but only CEO/admin companions activate. Department, position, skill, learning, link, floorplan, status and event writes share one transaction; deactivation rejects open linked work. |
| ADR-033 | 2026-09-07 | Event-projected HQ and governed industry packs remain persisted operational views | Headquarters activity and scorecards derive from persisted events/rows; industry packs are inert templates until CEO activation. UI projections never create operational or financial facts. |
| ADR-034 | 2026-09-07 | A paired admin phone is a CEO actor for operations, never for root authority | `_is_ceo_actor` accepts the owner or a `companion-admin-*` principal, covering policy and consultant decisions, owner-inbox responses, HR actions and division proposals. Pairing, revenue, budget, rollback, model, feed and SLO operations stay strict `_ceo`. Scopes are served by `GET /api/v1/session` so a client never infers its own authority. |
| ADR-035 | 2026-09-07 | Dispatch recommend/autofill is advisory; mock always, live when configured | `GET …/dispatch-options` is the server parameter key. `POST …/dispatch-recommend` returns editable suggestions (`source` mock|live) and never calls `dispatch_project_brief`. Live uses `invoke_model` + validation; unusable/unavailable falls back to mock with notes. |
| ADR-036 | 2026-09-07 | Settings platform uses SQLite overlay; secrets status only; honest restart_required | Allowlisted non-secret knobs persist in `company_settings`; effective resolution is overlay → env → catalog default. PATCH/reset require `company.pause` + CEO/admin companion. Secrets API returns configured/missing only. Rate-limit keys store overlay but apply only after API restart; UI states that honestly. Host-bound IPs are read-only in GET. |
| ADR-037 | 2026-09-07 | ChatDev worker egress is opt-in allowlist + explicit Docker network | Default remains `--network none`. Mode `allowlist` requires host allowlist file, non-empty `https_hosts`, and `FS_CORP_CHATDEV_EGRESS_DOCKER_NETWORK`; never bare `bridge`/`host`. Status reports mode/count/ready without listing hosts. |
| ADR-038 | 2026-09-08 | Append-only finance adjustments; invoices are window snapshots | `billed_costs` stay immutable. Voids/partial credits live in `finance_adjustments`. `billed_cost_cents` means net. Internal invoices snapshot billable lines; period close writes `budget_period_closures`. |
| ADR-039 | 2026-09-08 | choose_model may prefer best benchmark quality; work-order replay is append-only | Among eligible profiles, max `quality` for a role wins when benches exist; else ordered pick. `work_order_replays` freezes outcomes; identical digest replay returns prior result without ChatDev re-execution. |
| ADR-040 | 2026-09-08 | Worker host registry without remote dispatch; SVG furniture from room_type | CEO registers remotes + heartbeat → ready/stale/disabled on `/workers/status`. Dispatch stays same-host. TailscaleKit stubbed. Desk furniture glyphs bind only to persisted room types. |
| ADR-041 | 2026-09-08 | Shared cosmic-glass tokens for desk + companion | Single `assets/cosmic-glass-tokens.css` served at `/static` and imported by companion; M10-04 version chrome + HQ keyboard. |
| ADR-042 | 2026-09-08 | Remote pull agent with explicit host routing; mock-complete v1 | `worker_host_id` enqueues `remote_worker_jobs`; agent claims/completes with host token. Default dispatch stays same-host. No remote Docker yet. |
| ADR-043 | 2026-09-08 | Opt-in prefer remotes; fail closed if none ready | `FS_CORP_PREFER_REMOTE_WORKERS` auto-picks first ready host by label/id when `worker_host_id` omitted. Explicit id wins. |
| ADR-044 | 2026-09-08 | Opt-in remote container with host-token gateway relay | Remote agents may opt into container execution with `--network none`; the agent relays allowlisted gateway operations. Default remains mock-complete. No remote egress this slice. |
| ADR-045 | 2026-09-08 | Public `/welcome` landing and marketing campaign furniture | FastAPI serves a cosmic-glass landing while the companion remains at `/`; desk HQ maps persisted marketing room types to `campaign` furniture. |
| ADR-046 | 2026-09-08 | Remote claim embeds fail-closed ChatDev egress policy | Agents attach allowlisted Docker networks only when locally ready; forbidden names coerce to none at claim; no hostnames cross the wire. |
| ADR-047 | 2026-09-10 | Companion domain shell and CEO Needs-you spine | Five primary domains regroup existing capabilities; Home projects persisted decisions/inbox only; shared Syne/Manrope fonts unify companion, desk and welcome. |
| ADR-048 | 2026-09-10 | Local Browse/Manage modes for companion Work and People | Persisted lists/details and in-row actions default to Browse; create/enroll/configure controls move to Manage; Finance retains its existing sub-tabs without a second mode layer. |
| ADR-049 | 2026-09-11 | Desk IA matches companion five domains | Desk rail grouped Home · Work · People · Money · More; page sections reordered; hybrid Home keeps HQ high; Scorecard under Work; no ID renames or domain panes. |
| ADR-050 | 2026-09-11 | Companion Projects Browse split workspace | Projects Browse uses list|detail split; detail holds dispatch workspace; Manage remains enroll/assign; medium empty/section polish on sibling panels; no URL sync or Finance ModeSwitch. |
| ADR-051 | 2026-09-11 | Corporate and Workers Browse section consistency | Corporate Browse lists use section-head + panel-empty; Workers title sits outside the list card; no capability or API changes. |
| ADR-052 | 2026-09-11 | Org Browse and Manage section-head consistency | Organization catalog and Manage forms use section-head titles matching Corporate/Workers; no capability or API changes. |
| ADR-053 | 2026-09-11 | Corporate Browse clusters with narrow sub-tabs | Corporate Browse groups Strategy · Structure · People · Coordination; segmented cluster tabs below 720px; Manage section-head titles only; no URL sync or new APIs. |
| ADR-054 | 2026-09-12 | Projects list-row span + Clear on loading | Projects Browse list rows use span.muted inside buttons; loading detail shows Clear selection; no URL sync or API changes. |
| ADR-055 | 2026-09-12 | Companion URL sync for tab and project | Query `tab`/`project` with replaceState; unknown project clears silently; pairing hash unchanged; no Router. |
| ADR-056 | 2026-09-12 | Manage visual groups with shared hybrid chrome | Org/Corporate/Projects/Workers Manage use ManageClusters + shared useWideViewport; no URL sync or API changes. |
| ADR-057 | 2026-09-12 | Empty-list unknown-project URL clear | Gate unknown `?project=` clear on `projectsLoaded` after successful refresh; failed fetch keeps deep link; silent clear; no new APIs. |
| ADR-058 | 2026-09-12 | Mode/cluster/group companion URL sync | App-owned `mode`/`cluster`/`group` with replaceState; omit defaults; panels controlled; pairing unchanged. |
| ADR-059 | 2026-09-12 | Finance Browse/Manage with URL sync | Finance ModeSwitch + ManageClusters lists-vs-forms; finance in MODE_CAPABLE_TABS; group in browse+manage; close-period stays Browse; no new APIs. |
| ADR-060 | 2026-09-12 | Desk Finance surface | Expand `#budget` into Finance label + summary/lists/forms/close; keep id; no ModeSwitch; no new APIs. |
| ADR-061 | 2026-09-12 | Companion finance URL polish | Drop dead Close-period focus; cold-load/popstate use defaultGroupFor; tsx urlState harness; no new APIs. |
| ADR-062 | 2026-09-12 | Desk Finance polish | Session pause gate via /api/v1/session; openRoom simulated spend; #budget-scoped dump ban; no new APIs. |
| ADR-063 | 2026-09-12 | Companion tab/mode URL flash fix | Batch tab/mode sibling resets in selectTab / handlePanelModeChange; remove lagging reset effects; extend tsx harness; no Router. |
| ADR-064 | 2026-09-14 | Desk Finance init-time mutate disable | Finance mutate controls ship disabled with visible #finance-scope-notice; setFinanceMutateEnabled(false) at init; session/403 paths unchanged. |
| ADR-065 | 2026-09-14 | Desk Organization session mutate gate | Organization Manage fail-closes via session organization.write (markup + init + shared session with Finance + 403); seven #departments submits only. |
| ADR-066 | 2026-09-14 | Desk corporate write forms session gate | Extend organization.write fail-closed gate to scorecard/cross-dept/corporate-upgrades static submits + dynamic Close/Accept via setOrgMutateEnabled. |
| ADR-067 | 2026-09-14 | Desk remaining session gates | People/Activate/promotions/staffing use organization.write; dispatch submit/recommend use project.enroll via setDispatchEnrollEnabled; README/VERIFICATION honesty. |
| ADR-068 | 2026-09-14 | Finance open-next and pricing honesty | Explicit open-next after close; pricing honesty on finance summary; no Alembic; no auto-rollover on close. |
| ADR-069 | 2026-09-14 | Consultant work-order measured before/after | Baseline/after ops snapshots on authorize/complete; GET measurements; desk + companion Home; no invented scores; Alembic 0029. |
| ADR-070 | 2026-09-14 | Provider invoice allocations | New `provider_invoices` + `provider_invoice_allocations`; immutable billed rows; variance informational only; no Stripe; API + desk + companion; Alembic 0030. |
| ADR-071 | 2026-09-14 | Work-order measurement hardening | Co-commit baseline/after with replay writes; `json_extract` list filter; denied-scope GET test; no Alembic; no UI/auth change. |
| ADR-072 | 2026-09-14 | ChatDev-in-worker depth | Opt-in Dockerfile `uv sync` + `chatdev_deps` label; status `deps_ready`; gateway billed contract test; optional fail-closed smoke; control plane still has no ChatDev install. |
| ADR-073 | 2026-09-14 | ChatDev worker native build deps | Opt-in image installs `build-essential` + cairo headers for `uv sync` (pycairo); purge toolchain after sync; keep `libcairo2` at runtime. |
| ADR-074 | 2026-12-18 | Interactive corporate HQ world, layered sprites & Desk wildcard scope fix | Modular `/static/hq/*` world engine (isometric + 2D tactical blueprint + Floorplan Architect + Sprite Studio + SSE) and Companion `HqWorldView` strictly project persisted state; floorplan `room_detail` queries real department tasks/deliverables/models/costs; Desk session gate accepts wildcard `*` and closes floorplan/local-enroll scope gaps. |
| ADR-075 | 2026-12-18 | Finance refunds, atomic provider CSV import, study URL fetch & consultant review trigger | Add `refund` adjustment kind (bounded by remaining creditable, immutable `billed_costs`), atomic `POST /finance/provider-invoices/import-csv`, allowlisted `POST /learning/{id}/study-url`, and cooldown-gated `POST /consultant/reviews/run`; no Alembic revision required. |
| ADR-076 | 2026-12-18 | Self-contained macOS (.dmg/.pkg) and Windows x64 (NSIS/Portable) desktop installers | Package `company/desktop_launcher.py` with SHA-256-verified relocatable CPython 3.12 (`python-build-standalone`) and pre-installed binary wheels; per-user writable data directories; strict loopback bind by default; arbitrary-cwd Alembic path fix. |
| ADR-077 | 2026-12-18 | Full Settings & Config pages + universal Agent API to any-role assignment | Universal provider adapters (OpenAI-compatible, Anthropic, Gemini, Ollama/LM Studio/vLLM local, custom HTTP agent, mock) with env-only `credential_ref` validation (rejects raw API keys and secret headers); full profile CRUD + role routing matrix across company/department/position/employee/task; full Settings & Config + Agent Routing UI on both Desk and Companion. |
| ADR-078 | 2026-12-18 | Native desktop API Manager app, per-model thinking levels & fail-closed token budgets | Add `company/api_manager_app.py` (standalone native Tkinter/ttk utility packaged into macOS `FS-Corporation API Manager.app` and Windows `Launch-API-Manager.vbs`/Start Menu), first-class `thinking_level` (`off`\|`low`\|`medium`\|`high`\|`max`) wired to OpenAI/Anthropic/Gemini/custom providers, `POST /model-profiles/{id}/thinking`, persisted `GET /model-usage` telemetry, and fail-closed `FS_CORP_TOKEN_BUDGET` + per-profile `token_budget` enforcement. |
| ADR-079 | 2026-12-19 | Paramount CEO Dashboard overhaul, Interactive 3D Corporate Campus & full feature parity | Add zero-CDN real-time 3D perspective Headquarters engine (`assets/hq/world-3d.js`) with 360° orbit/tilt/pan/zoom, smart room-centroid auto-framing, camera-aware cutaway walls, procedural 3D furniture & articulated sprites, parabolic cross-dept arcs, 3 lighting themes (`cosmic`\|`dusk`\|`blueprint`), and collision-free screen-space labels; eliminate all CEO Desk layout/overlap defects (`assets/hq/desk-ui.css`); surface all remaining documented workflows (`assets/hq/desk-features.js`) plus read-only `GET /governance` and `GET /signals`. |
| ADR-080 | 2026-12-19 | End-to-end Gemini v1beta API chain hardening, API-gated Auto-Generate Workforce & Full Workflow, and full Playwright/Chromium UX refinement pass | Harden full Gemini chain across `model_provider.py` (Gemini 3 `thinkingLevel` `maxOutputTokens` headroom, `responseMimeType`, `systemInstruction`, `promptFeedback.blockReason`, `GEMINI_BASE_URL` override, `active_providers`), `dispatch_recommend.py` (prefer configured/assigned Gemini over unconfigured placeholders), `worker.py` (gateway-mediated `invoke_model` in isolated workers), `local_secrets.py` (value-tracked vault sync never clobbering host env), `verify_model_provider.py`/`check_owner_config.py`; add fail-closed `company/auto_bootstrap.py` + `GET /company/api-connection` + `POST /company/auto-generate-workforce` + `POST /company/auto-generate-workflow` (Desk Auto-Launch Studio & API Manager); fix real UX defects caught in 20-group full-UX Chromium audit (`#esc-kind` enum, `#wh-url` required HTTPS origin, `/favicon.ico`, live vault focus/sync refresh, accordion grid `align-items: start`, elevated 3D orbit pitch, active-first telemetry sorting, 1280px select fit). |
| ADR-081 | 2026-12-21 | Native fs-tech.io SSO session verification for CEO Desk admin/read-only authority | Verify fs-tech.io session cookies/tokens against `FS_CORP_FSTECH_API_URL` without pasting owner tokens while preserving loopback owner token precedence and fail-closed read-only scoping. |
| ADR-082 | 2026-12-21 | AI Recruiting Office, per-connection USD dollar spend limits, tabbed CEO Desk & enhanced interactive 3D HQ | Add Alembic `0031_recruiting_and_interactions`, fail-closed integer-cent `spend_limit_cents` caps, AI candidate generation/customization/hiring, direct 3D employee chat with speech bubbles, resizable/fullscreen 3D HQ with Room Zoom HUD, and 6 grouped Desk tabs. |
| ADR-083 | 2026-12-21 | AI Recruiting multi-provider failover, bottom sitemap footer & installable mobile web-app UX | Rank stable production models ahead of preview models, automatically fail over across active AI connections on 429/quota/transient errors, map upstream provider failures cleanly to HTTP 429/502 (never raw 500), relocate text sitemap links (`Home · Work · People · Money · More`) to a bottom `<footer>`, add standalone PWA manifest (`/desk-manifest.webmanifest`), mobile bottom-sheet 3D HUD, and two-finger pinch-to-zoom. |
| ADR-084 | 2026-12-21 | Self-healing department seats on Quick Hire & one-click Quick Hire All Available Seats for minimum operating staffing | Add `Company.ensure_department_seat()` + catalog seat backfill in `bootstrap_starter_workspace()` so `appoint_head()` and Recruiting Quick Hire never fail with `Seat missing; seed catalog first`; fix `list_openings()` filled-head status check (`active`/`filled`) and expose `minimum_operating_openings`; add fail-closed `POST /api/v1/recruiting/quick-hire-all` (`quick_hire_all_operating_seats`) that ranks competing draft applicants by mission/skill fit and AI-generates elite Department Heads for all remaining vacant operating department seats in batches. |
| ADR-085 | 2026-12-22 | Guided Desk and event-backed boardroom discussions | Preserve policy checks, explicit model invocation and saved Architect coordinates. |
| ADR-086 | 2026-12-22 | Private assignment repositories and exact owner approval | Keep drafts out of upstream history and enforce separate review and delivery commands. |
| ADR-093 | 2026-12-27 | Plain-language graphite-and-blue app shell over CEO Desk & Companion PWA (v0.4.4) | Five places (Today, Office, Projects, People, Money) + Settings drawn over existing panels with full v0.4.3 Boardroom/Audio/Wizard/Repo/Metrics/OTA/Desktop-auth integration; no endpoint, schema, or scope changes. |
| ADR-094 | 2026-12-28 | Custom workers from documented Markdown blueprints (`.md`) + validated sprite images (v0.4.5, Alembic `0032`) | Pure-Python `format_version: 1` YAML-frontmatter + Markdown parser (`company/custom_worker.py`), magic-byte PNG/WebP/JPEG BLOB storage in `worker_sprite_images` (rejecting SVG/HTML), atomic transactional worker creation, round-trip `.md` export, 2D/3D/Companion sprite rendering, voice casting integration, and strict persona-vs-policy authority boundary. |
| ADR-095 | 2026-12-28 | AI Room & Department Architect chat agent, ideal employee auto-hire, and first-class Human employees (v0.4.6) | Fail-closed `/api/v1/org/architect/{chat,apply}` endpoints (`company/org_architect.py`) and split-pane Desk builder (`assets/hq/org-architect.js`) drafting department context/rules/goals and auto-hiring ideal employees to appropriate departments/seats, plus first-class `employee_type: "human"` support across Core, `.md` blueprints, Desk, 3D HQ, and Companion Phone (Alembic stays at `0032`). |
| ADR-096 | 2026-12-28 | Job locked-item correction & prompt fulfillment, hideable 3D Right-now list, one-click fill-all-open-positions, and Investment Paper-Trading Lab + PoC-gated Broker/Wallet connectors (v0.4.7, Alembic `0033`) | Eliminates multi-screen lock friction via `company/job_unlock.py` (preserving versioned grants, independent QC, and independent study certification), unblocks `blocked_vacant_head` on `appoint_head`, makes 3D `"Right now"` collapsible, adds `fill_all_open_positions` for all vacant heads & specialist roles, and adds integer-cent pretend-money portfolios, pure-SVG trend/allocation/performance charts, real-time HTTPS quotes, market learning journal, and fail-closed PoC-gated E*TRADE/Alpaca/Schwab/Coinbase/Kraken/crypto wallet connectors (`0600` vault secrets only). |

### ADR-010 detail

**Context.** M1 requires an authenticated local control service, schema migrations, and the proposed `/api/v1` contract. The v0.2.0 core is a standard-library CLI with ad-hoc `CREATE TABLE IF NOT EXISTS` and trusted actor strings.

**Decision.** Implement the control service with Python 3.12, FastAPI, and Uvicorn bound to `127.0.0.1`. Version the schema with Alembic. Keep SQLite for single-owner local operation. Keep `company.core.Company` as the domain engine so the existing unittest suite remains the invariant gate. Identity comes from bearer tokens, never from request bodies.

**Alternatives considered.**

- stdlib `http.server`: no request schemas, no dependency, but weak validation and more custom code for the command envelope.
- Django: batteries included, heavier than a loopback command API and further from ChatDev's FastAPI/Starlette ecosystem.

**Consequences.** `pyproject.toml` gains `fastapi`, `uvicorn`, and `alembic` (Alembic brings SQLAlchemy). The offline demo CLI must still run without talking to the network. The service must not be advertised as a trusted remote API. Live ChatDev, GitHub, and market adapters remain disabled.

### ADR-011 detail

**Context.** The owner asked the company to take firmware and board-support work (ESP32, Raspberry Pi, RockPro64 and similar) and to have pertinent employees learn online when the current skill configuration cannot perform the work.

**Decision.** Treat hardware as software-for-boards, not physical fabrication. Persist a skill catalog, project capability rows, learning assignments, and certified `acquired_skills`. Block `draft` / `review` / `prepare_pr` while required skills are missing. Study uses the same HTTPS metadata ingest as market signals. Certification requires an independent CEO reviewer. `LearningAdapter.fetch` is allowlisted HTTPS only (`config/learning-sources.example.json` / `FS_CORP_LEARNING_SOURCES_FILE`); page text remains task data, not policy.

**Alternatives considered.**

- Immediate live crawl of vendor docs: contradicts fail-closed adapters and would treat untrusted page text as operational input.
- Ungated hardware dispatch with a prompt reminding agents to learn: prompts are not access control.

**Consequences.** Alembic revision `0002_hardware_skills`. Software projects without a hardware capability row remain ungated. Page text cannot amend policy.

### ADR-012 detail

**Context.** The owner required a Quality Control department to verify all work and an HR department to oversee employee development and training.

**Decision.** Add Quality Control as a catalog department. Record `qc_inspections` against the exact artifact hash. The producer and CEO cannot inspect. Acceptance requires the latest inspection to be `pass`. Rename People and Training to Human Resources, keep catalog id `people`, activate it, and let HR Director or Training Specialist certify skills alongside the CEO.

**Alternatives considered.**

- Reuse Engineering QA Engineer as the company-wide gate: that stays in-team testing and is not independent.
- Create a second HR department beside People: duplicate training ownership.

**Consequences.** Alembic revision `0003_quality_control`. Demo and acceptance tests inspect before accept. The Master Consultant remains advisory.

### ADR-013 detail

**Context.** The owner required regular training for all employees, documented training for review, performance goals/reviews/trending, and configurable attributes and backgrounds for new employees.

**Decision.** Persist `employees`, `training_records`, `performance_goals` and `performance_reviews`. Pertinent skills come from `config/employee-development.json`. Hire assigns training. Overdue certified skills (default 90 days) are reassigned by `schedule_company_training`. Hired employees cannot dispatch while overdue. Training records capture study summaries for HR review. Reviews are independent integer scores with a last-two-point trend.

**Alternatives considered.**

- Treat catalog positions as employees: no background or review history.
- Auto-fetch training content: contradicts fail-closed adapters.

**Consequences.** Alembic revision `0004_employee_development`. Demo fixture actors who are not hired remain ungated by the training cycle.

### ADR-014 detail

**Context.** M3 requires isolated workers that cannot read the control-plane database or mutate policy. The queue, gateway recheck, and mock ChatDev adapter already exist in-process.

**Decision.** Add `company.worker` with a `SubprocessWorkerRuntime` that spawns a child process. The child runs `MockChatDevAdapter` locally and requests effects through a pipe to the parent, which enforces an allowlisted gateway. `ContainerWorkerRuntime` runs `--network none` containers over a scratch-directory gateway; it fails closed with `NotImplementedError` when Docker or the worker image is unavailable. Persist `worker_runs` for audit.

**Status update (0.3.41).** `ContainerWorkerRuntime` is implemented and is the fs-dev default when Docker, the image, and scratch are ready (`FS_CORP_DEFAULT_WORKER_RUNTIME=container`). The `NotImplementedError` path is now the unready case, not the whole runtime.

**Alternatives considered.**

- In-process dispatch only: no isolation boundary for upstream tool execution.
- Give workers a read-only DB replica: still exposes grants, approvals, and secrets paths.

**Consequences.** Alembic revision `0005_worker_runs`. API route `POST /api/v1/tasks/{task_id}/dispatch-worker`. Subprocess isolation is not a full sandbox; container mode remains owner-configuration work.

### ADR-015 detail

**Context.** The owner requested a smartphone companion to view company/project statistics, approve proposals, deploy projects to department heads, and respond to team feedback—effectively running the corporation from a phone.

**Decision.** Add M8 APIs: `GET /api/v1/dashboard`, project list/detail, unified decisions inbox, owner inbox with `owner_requests`, `POST /api/v1/projects/{id}/dispatch-brief`, and `GET /api/v1/events/stream` (SSE). Ship a Vite/React PWA in `companion/` and document Tailscale access with `--allow-remote`. Optional Expo shell in `companion-native/` loads the PWA.

**Alternatives considered.**

- Public cloud API without VPN: contradicts loopback-first security posture for v1.
- Native-only app without shared API: duplicates governance logic on the device.

**Consequences.** Alembic revision `0006_mobile_companion`. New scope `owner.escalate` for head escalations. PWA polls every 15s; SSE available for live refresh. Push subscriptions persist from 0.3.9 (`0008_push_notifications`); live Web Push stays fail-closed until VAPID keys exist.

### ADR-016 detail

**Context.** M9 requires a production hosting path on an owned Debian machine (`fs-dev`) so the owner can use the mobile companion on LAN (`192.168.4.100`) and optionally Tailscale, without exposing the raw control API on the network.

**Decision.** Run the control API **natively** under systemd bound to **loopback only** (`127.0.0.1:8000`). Terminate TLS and serve the companion PWA with **Caddy** on the LAN edge. Use **Docker only for isolated workers** (image and compose scaffold); do not containerize the control plane in phase 1. Reserve **`192.168.4.101`** for phase-2 worker/internal traffic.

**Alternatives considered.**

- Containerize the full stack (API + Caddy): adds operational complexity without isolation benefit for the control plane on a single owner host.
- Bind API directly to LAN/Tailscale with `--allow-remote`: acceptable for dev; production fs-dev keeps API on loopback and proxies through Caddy on 443.
- Public internet exposure without VPN: contradicts loopback-first security posture.

**Consequences.** `deploy/fs-dev/` ships `install.sh`, systemd unit, Caddyfile, ufw example, and worker Dockerfile/compose. Runbook in [25-fs-dev-deployment.md](25-fs-dev-deployment.md). Same-host phase 2 sets `FS_CORP_DEFAULT_WORKER_RUNTIME=container`, reports `worker_nic_present` for `.101`, and optionally policy-routes `fs-corp` egress via `.101` (`FS_CORP_GATEWAY_EGRESS=worker_nic`). Workers remain `--network none`. A dedicated second worker host remains optional.

### ADR-018 detail

**Context.** M8 mobile companion needed frictionless phone onboarding without embedding the root owner bearer token in QR codes or URLs. Owners also need to delegate read-only or user-level mobile access separate from full CEO mobile actions.

**Decision.** CEO desk issues one-time pairing tickets stored with an `access_level` (`read_only`, `user`, `admin`). QR encodes only `pair_url` with `#fs-pair={ticket}`. Redeem creates a **service principal** with level-specific scopes; `admin` maps to `COMPANION_SCOPES`, never `kind: owner`. Optional `FS_CORP_TAILSCALE_AUTHKEY` is returned **only** on redeem. `FS_CORP_PUBLIC_URL` sets the recommended origin for pair URLs on fs-dev.

**Alternatives considered.**

- Put owner token in QR: rejected — phone compromise would equal root authority.
- Client-selected level on redeem: rejected — level is bound at issue time in the database.
- Server-side Tailscale join for phones: rejected — kernel VPN join is device-local; PWA cannot join; native shell may consume auth key in phase 2.

**Consequences.** Alembic `0010_pairing_tickets`, `0011_pairing_access_level`. Routes `GET/POST /api/v1/remote-access*`. Companion auto-redeems hash on load and scope-gates UI. Dev preview may set `FS_CORP_ALLOW_CORS=1` for loopback companion on `:4173`.

### ADR-021 detail

**Context.** M4 needed github.com to deliver events into the company. Every other mutation requires a bearer token, but GitHub cannot present one. Recorded retroactively on 2026-09-07 during the full-project audit; the decision shipped in 0.3.39.

**Decision.** `POST /api/v1/github/webhooks` skips the bearer check and authenticates the *request* instead: HMAC SHA-256 over the raw body against `GITHUB_WEBHOOK_SECRET`, compared in constant time. Unsigned, mismatched, or unconfigured requests are rejected. Deliveries persist in `github_webhook_deliveries` keyed by delivery id so a redelivery is a replay, not a second effect. Webhook payload content is task data only; it never changes policy, grants, or budgets.

**Alternatives considered.**

- Poll the GitHub API instead: rejected — higher latency and API cost for the same information, and still needs credentials.
- A shared bearer token in a query string: rejected — leaks into logs and proxy history, and GitHub offers HMAC natively.
- Accept unsigned events when the secret is unset: rejected — that is fail-open. Without a configured secret the route refuses everything.

**Consequences.** Alembic `0012_github_webhook_deliveries`. `GET /api/v1/github/status` reports `webhook_secret_configured` without returning the secret. Live `ping`, `push`, and `pull_request` deliveries returned 200 on fs-dev. Spec: `docs/superpowers/specs/2026-09-07-github-webhooks-design.md`.

### ADR-022 detail

**Context.** fs-dev sits on a private LAN behind `192.168.4.100` with no public address. github.com must reach exactly one path. Recorded retroactively on 2026-09-07; shipped in 0.3.37.

**Decision.** Use Tailscale Funnel scoped to the webhook path rather than opening the LAN. `deploy/fs-dev/tailscale-funnel-webhooks.sh` serves `/api/v1/github/webhooks` at the tailnet DNS name, gated on `FS_CORP_TAILSCALE_FUNNEL_WEBHOOKS`. Off by default; the operator opts in per host and Tailscale requires a separate consent step.

**Alternatives considered.**

- Router port forwarding to `.100`: rejected — exposes the whole Caddy edge, and the control API sits behind it.
- A public cloud relay: rejected — a new vendor and a second place credentials could leak, for one inbound path.
- Funnel the entire site: rejected — the companion and desk have no reason to be internet-reachable.

**Consequences.** `company/tailscale_funnel.py` probes state and reports it in `GET /api/v1/github/status` as `funnel_webhooks`. `FS_CORP_GITHUB_WEBHOOK_PUBLIC_URL` records the URL to paste into the GitHub App. The public surface is one path that already fails closed without a valid HMAC (ADR-021). Spec: `docs/superpowers/specs/2026-09-07-tailscale-funnel-webhooks-design.md`.

### ADR-023 detail

**Context.** ADR-016 reserved `192.168.4.101` for workers, and documentation drifted toward calling it a "worker host". It is a second address on the *same* machine. Operators had no way to see whether it was actually assigned. Shipped in 0.3.41.

**Decision.** Name it the **same-host worker plane** and expose `worker_plane` on `GET /api/v1/workers/status` as `{mode, ip, present, state, reasons}`, where `state` is `healthy` (configured and assigned), `degraded` (configured but absent from every interface), or `unset`. The check is **soft**: a degraded plane never blocks container dispatch. `scripts/verify_fs_dev_workers.py` warns on stderr, and only the explicit `--require-plane` flag turns a degraded plane into a non-zero exit.

**Alternatives considered.**

- Fail closed on a missing `.101`: rejected — workers run `--network none` and never bind the address, so blocking dispatch would deny work for a condition that does not affect it. The one thing `.101` does affect, gateway egress, already reports its own readiness.
- Stay silent when unset: rejected — operators could not tell a deliberate single-address host from a misconfigured one.
- Provision a genuinely separate worker host now: deferred — no capacity case yet; it stays an optional track.

**Consequences.** `company/worker_status.py` gains `worker_plane_summary()`. Flat `worker_nic_ip` / `worker_nic_present` remain inside `gateway_egress` for compatibility. Documentation now says "same-host worker plane" wherever it previously said "worker host". Spec: `docs/superpowers/specs/2026-09-07-worker-plane-design.md`.

### ADR-024 detail

**Context.** ADR-001 and ADR-009 require that upstream workflow code with tool execution never run in the privileged control process. Enabling ChatDev in one step would have coupled the SDK, the worker path, and the image together, with no safe intermediate state. Shipped as 0.3.38 through 0.3.40.

**Decision.** Three opt-in slices, each independently reversible. Slice 1 adds `ChatDevAdapter` calling the pinned `run_workflow` when `CHATDEV_HOME` is set, fail-closed otherwise, tested against a fake SDK. Slice 2 runs it in the worker and makes the control plane **deny** the live SDK unless `CHATDEV_ALLOW_CONTROL_PLANE` is explicitly set. Slice 3 makes the ChatDev pin an optional build argument of the worker image; the default image stays mock-only, and container dispatch does not forward the control-plane allow flag.

**Alternatives considered.**

- Install ChatDev in the control-plane virtualenv: rejected — that is exactly the boundary ADR-001 exists to protect.
- Follow ChatDev `main`: rejected by ADR-002; the pin is verified and reported.
- Bake ChatDev into the default worker image: rejected — every deployment would carry the dependency and its supply-chain surface whether or not it was used.

**Consequences.** `GET /api/v1/chatdev/status` reports `pin`, `home_set`, `configured`, `pin_verified`, `control_plane_allowed`, `worker_live_ready`, and `worker_image_chatdev` read from `org.fs_corporation.chatdev_*` image labels. `CHATDEV_SKIP_PIN_CHECK` exists for offline builds and is surfaced as `pin_check_skipped` rather than hidden. Live ChatDev execution is still unverified: the image carries pinned source, not a full dependency install, and `--network none` workers have no egress. Specs: `docs/superpowers/specs/2026-09-07-chatdev-adapter-slice{1,2,3}-design.md`.

### ADR-025 detail

**Context.** `deploy/fs-dev/install.sh` runs `cd companion && npm run build`. With Vite 6 and `vite-plugin-pwa` 0.21.2 `injectManifest` pointing at `src/sw.ts`, the main bundle finished but the service-worker Vite build hung at 0% CPU and never wrote `dist/sw.js`. Upgrading the plugin alone still hung or crashed on Node 18 (`crypto is not defined` in serialize-javascript / terser).

**Decision.** Use `strategies: "generateSW"` and keep push / notificationclick handlers in `public/sw-push.js`, loaded via Workbox `importScripts`. Pin `vite-plugin-pwa` ^1.2.0. On Node 18, preload `scripts/polyfill-crypto.cjs` and set Workbox `mode: "development"` so SW generation skips terser minify.

**Alternatives considered.**

- Stay on injectManifest and debug the hang: abandoned after repeated indefinite hangs on Node 18 and 20.
- Require Node 20+ only: rejected for fs-dev, which is still on Node 18-compatible tooling.
- Drop the PWA plugin: rejected — offline shell and autoUpdate registration are still wanted.

**Consequences.** Builds exit and emit `dist/sw.js` plus copied `sw-push.js`. Workbox assets are unminified in development mode (acceptable for a private companion). Phone offline / update-on-reload needs an owner smoke check after the next fs-dev companion rebuild. Expo/`companion-native` audit findings remain a separate tree.

### ADR-026 detail

**Context.** R12 and ADR-007 require estimated, reserved, actual billed cost, and simulated credits to stay separate. Through 0.3.47 the schema had ledger/reservations/estimates only; live `invoke_model` returned a mislabeled token count as `cost_cents` and never persisted it. No revenue table existed.

**Decision.** Add `billed_costs` and `revenue` (Alembic `0013`). On successful live invoke, insert a billed row with `usage_tokens` and `amount_cents` from optional pricing (`cents_per_1k_tokens` / `FS_CORP_MODEL_CENTS_PER_1K_TOKENS`), else `0`. Mock writes nothing. CEO `record_revenue` writes revenue only. `status()` exposes `billed_cost_cents` and `revenue_cents` beside `simulated_spend_cents`.

**Alternatives considered.**

- Persist token counts as cents: rejected — dishonest minor units.
- Insert billed rows only when priced: rejected — loses the audit trail of live calls.
- Full invoice/refund engine: deferred.

**Consequences.** Spec: `docs/superpowers/specs/2026-09-07-billed-cost-revenue-design.md`. HTTP command for revenue can follow; core writer is the authority. Benchmark dead-table cleanup remains a separate M10-03 item.

### ADR-027 detail

**Context.** A project brief previously accepted one shared budget for multiple departments and could dispatch dormant departments. That obscured budget ownership and represented unavailable departments as ready.

**Decision.** Require a `department_budgets` mapping, reject dormant departments until the CEO or authenticated admin companion activates them for the project, and record each dispatch as `queued_for_head` only for an active occupied head seat or `blocked_vacant_head` otherwise. Optional grant `departments` scopes fail closed when a department-aware action does not match. Roster and activation controller commands accept the same admin-companion principal class as enroll and dispatch.

**Alternatives considered.** Silently split one budget was rejected because allocation would be invented. Auto-activating departments on dispatch was rejected because activation is an explicit owner decision. Treating vacant seats as queued was rejected because no head can receive the work.

**Consequences.** The dispatch API is intentionally breaking for callers using `departments` plus one `budget_cents`; all in-repository callers now send explicit per-department amounts. Task 4 stores routing status and head identity but does not assign specialists or create the Task 5 head inbox.

### ADR-028 detail

**Context.** Task 4 persisted which occupied head should receive a project dispatch, but
it did not provide an inbox, authorize specialist selection, or create executable queue
work. Treating `queued_for_head` as specialist assignment would bypass both roster and
worker-grant controls.

**Decision.** Read head inboxes from persisted open dispatches. A non-CEO assigner must
occupy the department's active head seat and hold a current `work.assign` grant for the
project and, when present, department. The assignee must be active on that department's
roster or hold a project grant; `queue_task` independently enforces the assignee's action,
budget, skills, and training gates. Vacating a head blocks that head's unassigned
dispatches and cancels queue rows linked through `dispatch_assignments`.

**Alternatives considered.** Prompt-only head authority was rejected because prompts are
not access controls. Queueing under the head identity was rejected because it would charge
and authorize the wrong principal. Automatically re-opening vacancy-blocked dispatches on
appointment was deferred because reassignment should be an explicit state transition.

**Consequences.** The API exposes scoped inbox read and assignment commands, while core
authorization remains authoritative. The queue write precedes the assignment transaction
so queue validation failure cannot mark a dispatch assigned; callers should use the API's
idempotency key for retry-safe command execution. In v0.3.51 the desk and companion expose
this persisted inbox and assignment path alongside honest seat/roster state; the UI does not
derive authority from titles or reporting lines.

### ADR-029 detail

**Context.** Cross-department commitments need ownership, schedule, acceptance, and
escalation metadata before they become executable worker tasks. Adding these mutable
coordination fields to immutable execution `work_orders` would mix organizational acceptance
with the policy-bound runtime envelope.

**Decision.** Persist `cross_department_requests` separately. A non-CEO creator must occupy
the active requesting-department head seat; a non-CEO accepter must occupy the active
delivering-department head seat. CEO and authenticated admin companions are explicit
overrides. Delivering departments must be active for the project. Org-chart edges, titles,
and chat content grant no authority.

**Alternatives considered.** Extending `work_orders` was rejected because accepting a
departmental request is not worker execution authorization. Copying the delivering principal
at creation was rejected because a later vacancy or replacement must take effect immediately.
Auto-activating dormant departments was rejected because activation remains an owner action.

**Consequences.** Alembic `0015_cross_dept_work_orders` adds the table. Create and accept
emit transactional audit events. The authenticated API supports create, actor-scoped delivery
list, and accept; no user-visible UI ships, so the package remains 0.3.51.

### ADR-030 detail

**Context.** Expansion events record earned growth but do not provide a stable editable grid,
department-room ownership, or an explicit way to report missing operational spaces. Rendering
requirements as rooms would invent state.

**Decision.** Persist floorplans and grid-positioned rooms separately from the expansion
ledger. Room types are constrained to the department catalog or requirement catalog; bounds
and overlap fail closed. Requirements record minimum capacity by department and room type.
Only the CEO or authenticated admin companion mutates layouts. Expansion-linked rooms cannot
be removed, preserving their growth provenance.

**Alternatives considered.** Deriving a layout from expansion order was rejected because it
cannot represent department ownership or edits. Storing the plan only in browser state was
rejected because restart and auditability are required. Materializing missing requirements as
placeholder rooms was rejected because the UI must not invent operational state.

**Consequences.** Alembic `0017_floorplans` adds the three tables and seeds catalog
requirements from `config/room-requirements.json`. The Desk renders persisted rooms on the 2D
grid and shows unmet requirements as warning chips; expansion isometric rendering remains the
fallback when no floorplan rooms exist. No package version bump is made for this phase.

### ADR-031 detail

**Context.** Persisted employees and room ownership identify who belongs in a department, but
the headquarters had no validated visual identity or concise, joined worker view. Inventing
sprites or capabilities in the browser would violate the building projection rules.

**Decision.** Store sprite-set catalogs separately from each employee's selected sprite.
Catalog-defined bodies, palettes, layers, and accessories are validated in the core. Human
Resources or the CEO may edit sprite and profile fields. Worker cards join only persisted
employee identity, acquired skills, active position assignments, and an optional sprite.
Missing sprites remain null and are rendered with an explicitly neutral placeholder.

**Alternatives considered.** Browser-only sprite choices were rejected because they would not
survive restart or support consistent validation. Generating a random sprite for every worker
was rejected because it would invent identity. Reusing model profiles as worker identity was
rejected because employees, positions, and model routing are intentionally separate.

**Consequences.** Alembic `0018_worker_identity` adds profile columns, `sprite_sets`, and
`worker_sprites`, seeded from `config/sprite-sets.json`. Organization-scoped APIs expose cards
and mutations, while core HR/CEO checks remain authoritative. Department rooms include
persisted staff with optional sprites; Desk markers fetch the corresponding card. No package
version bump is made for this phase.

### ADR-033 detail

**Context.** Corporate HQ phases added editable organization state, rooms, worker identity,
activity, staffing, divisions, and executive measures. A rich headquarters UI could otherwise
drift into invented occupancy, performance, revenue, or active business units.

**Decision.** Keep headquarters activity event-projected and compute the CEO scorecard only
from persisted operational rows. Accepted artifacts come from persisted acceptance events;
QC, dispatch, reservation/ledger, billed-cost, and revenue measures come from their dedicated
tables. Missing revenue remains zero and missing QC remains unmeasured. Industry packs remain
persisted templates whose departments, skills, learning assignments, and floorplans become
operational only through the existing CEO activation transaction. Objectives are separate
CEO/admin-authored records and do not rewrite measured results.

**Alternatives considered.** Client-side counters and demo revenue were rejected because they
would fabricate company performance. Treating an installed industry pack as an active division
was rejected because templates are not authority. Recomputing HQ occupancy from running model
processes was rejected because process presence is not a durable business event.

**Consequences.** Alembic `0023_ceo_scorecard` adds objectives and optional immutable scorecard
snapshots. The Desk labels the scorecard as measured from persisted operations, and all HQ
projections remain reproducible from durable company state.

### ADR-034 detail

**Context.** The HQ surfaces shipped to the companion were visible on a paired iPhone but inert.
Two independent causes: the native shell wrote a session into the WebView without `scopes`, so
every `canManage*` gate hid its controls; and several actions the `admin` pairing level already
carries scopes for (`policy.approve`, `consultant.decide`, HR and division writes) were checked
in core against the literal CEO string, so they would have returned 403 once visible.

**Decision.** Introduce `_is_ceo_actor(actor)` — the owner string or a `companion-admin-*`
principal — and use it for `_ceo_or_admin_companion`, `_hr_or_ceo` and `_division_proposer`, plus
`approve_policy`, `reject_policy`, `respond_owner_request` and `ConsultantDesk.decide`. Keep
strict `_ceo` on root authority: pairing issue/list/revoke, `record_revenue`, `set_budget_period`,
`rollback_policy`, `assign_model`, feed enrollment and `record_slo_observation`. Add
`GET /api/v1/session` so scopes are always server-derived, and have the companion hydrate from it
rather than trusting injected storage.

**Alternatives considered.** Hiding the HQ controls from phones entirely was rejected because the
`admin` level is documented as CEO mobile and already carries the scopes. Trusting client-injected
scopes was rejected because the server must remain the only authority. Granting root operations to
the phone was rejected: a lost device must not be able to re-pair itself, move money or roll back
policy.

**Consequences.** A stolen unlocked admin phone can approve proposals and edit the organization,
which the pairing level already implied; the owner mitigates by revoking the device from the desk.
Lower levels are unaffected because they redeem as `companion-read_only-*` / `companion-user-*`.
`GET /api/v1/session` is authentication-only by design so a read-only device can discover its own
limits.

### ADR-035 detail

**Context.** Owners needed a parameter key of valid dispatch-brief values and an AI-assisted
autofill of brief, criteria, and department budgets on desk and companion, without inventing
operational state or auto-dispatching.

**Decision.** Add `GET /api/v1/projects/{id}/dispatch-options` (templates, presets, remaining
max cents, full department catalog with `dispatchable`/`status`) and
`POST /api/v1/projects/{id}/dispatch-recommend` (advisory payload). Mock heuristics always work
offline; live uses existing `invoke_model` when model provider status is configured and live,
then validates department ids and clamps integer budgets. Fail closed to mock with
`live_unavailable` / `live_unusable` notes. Humans still submit via `dispatch-brief`. Auth matches
dispatch-brief (`project.enroll` + CEO or admin companion).

**Alternatives considered.** Auto-dispatch from the recommendation was rejected (authority and
safety). Putting heuristics only in the UI was rejected (parameter key must be server-owned).
Requiring Decisions-inbox approval for each recommendation was rejected as too heavy for editable
autofill.

**Consequences.** Live recommends may write `billed_costs` through `invoke_model`. Dormant
departments remain non-dispatchable until activated; UI blocks submit when a checked dept is
dormant. Recommendations never activate seats or invent HQ/revenue state.

### ADR-036 detail

**Context.** Settings **C** requires editing non-secret runtime knobs from the companion without
rewriting host `secrets.env`, while keeping secret values out of API responses and logs. Rate
limits are built at app startup; faking hot reload would mislead operators.

**Decision.** Add `company_settings` overlay with catalog validation and
`settings_runtime.effective(company, key)` resolution (overlay wins, then env, then default).
Expose `GET/PATCH /api/v1/settings`, `POST …/reset`, and `GET …/secrets-status`. PATCH/reset
auth: `company.pause` + `_ceo_or_admin_companion`. Secrets-status lists `configured` booleans
only, aligned with `scripts/check_owner_config.py`. Keys marked `restart_required` persist
overlay but do not change the in-process rate limiter until restart; companion shows explicit
copy. Host-bound LAN/worker/egress keys are GET-only.

**Alternatives considered.** Rewriting `secrets.env` from the phone was rejected (secret store
and audit boundary). Returning secret values for “debugging” was rejected. Hot-reloading the
rate limiter in slice A was rejected in favor of honest `restart_required` metadata.

**Consequences.** Operators can tune SSE idle, public URL, worker runtime default, model pricing,
ChatDev control-plane flag, and idempotency retention without shell access. Desk Settings and
expanded Settings sections (Company, Models, Feeds, …) remain follow-ons. Overlay does not
escalate scopes or invent HQ/financial state.

### ADR-037 detail

**Context.** Container workers stay `--network none` by default. Live ChatDev model calls need
HTTPS egress without opening unrestricted Docker bridge networking.

**Decision.** `FS_CORP_CHATDEV_WORKER_EGRESS` is `none` (default) or `allowlist`. Ready egress
requires a host allowlist file (`FS_CORP_CHATDEV_EGRESS_ALLOWLIST_FILE` with non-empty
`https_hosts`), plus an explicit Docker network name
(`FS_CORP_CHATDEV_EGRESS_DOCKER_NETWORK`). `ContainerWorkerRuntime` uses that network only when
ready; otherwise `--network none`. Never `bridge` or `host`. Status exposes mode, configured,
count, and ready — not the host list.

**Alternatives considered.** Full open worker network was rejected. Phone-editable allowlist was
rejected (host file only). Shipping unrestricted bridge behind a boolean was rejected.

**Consequences.** Operators must create the restricted Docker network and allowlist on the host
before ChatDev containers can egress. Misconfiguration fails closed to network-none.

### ADR-038 detail

**Context.** ADR-026 separated billed cost from simulated spend but deferred refunds, invoices,
and period rollover. Operators need auditable adjustments without rewriting live invoke rows.

**Decision.** Keep `billed_costs` immutable. Add `finance_adjustments` (void / partial_credit),
`invoices` (window snapshots of still-creditable lines), and `budget_period_closures`.
`status().billed_cost_cents` is net of adjustments; expose gross and adjustment totals too.
Finance mutations remain CEO-gated.

**Alternatives considered.** Mutating billed rows in place was rejected (weaker audit).
Provider invoice import / Stripe was rejected for P3.

**Consequences.** Companion Finance tab manages invoices, refunds, and period close.
Companion lists creditable `billed_costs` via `GET /finance/billed-costs` for refund UX; this is
read-only and does not change adjustment math.

### ADR-039 detail

**Context.** Model routing ignored recorded benchmarks; consultant work orders had no
identical-digest replay surface without re-running work.

**Decision.** `choose_model` optionally ranks eligible profiles by max `quality` for a role.
`work_order_replays` stores authorize/complete/replay rows; matching digest replay returns the
frozen outcome and does not invoke ChatDev.

**Alternatives considered.** Cost-first ranking and advisory-only notes were rejected for this
slice. Full workflow re-execution was rejected as out of scope.

**Consequences.** Call sites may pass benches via `Company.choose_model`. Replay APIs are
CEO-gated for mutations; list is `company.read`.

### ADR-040 detail

**Context.** Production P4 needed an honest second-host story without pretending remotes
execute work, plus TailscaleKit and furnished HQ without store binaries or art packs.

**Decision.** Persist `worker_hosts` with hashed heartbeat tokens. Heartbeats set ready/stale;
CEO can disable. `/workers/status` lists `remote_hosts`. Isolated dispatch remains local
subprocess/container only. `companion-native/tailscale_kit.ts` stubs TailscaleKit as
unavailable. Desk isometric adds SVG furniture from persisted `room_type` only.

**Alternatives considered.** Remote enqueue/agent in the same slice was rejected (no agent).
Shipping TailscaleKit binaries and photoreal art packs was rejected as out of repository
scope.

**Consequences.** Operators can register and monitor remotes before remote execution exists.
Org hierarchy milestone 5 docs mark cross-dept as implemented.

### ADR-041 detail

**Context.** Desk and companion duplicated cosmic-glass color tokens; M10-04 still lacked
primary version chrome and HQ keyboard access.

**Decision.** Share `assets/cosmic-glass-tokens.css` via `/static` (desk) and Vite import
(companion). Show backend `health.version` in desk rail footer and above companion tabs.
HQ plan/iso tiles use tabindex + Enter/Space. Light polish is token-driven only.

**Alternatives considered.** Keeping duplicated `:root` blocks (approach 1) was rejected by
owner preference for a shared file. A npm design-system package was rejected as overkill.

**Consequences.** Token edits land once; desk layout CSS and companion shell CSS stay local.

### ADR-042 detail

**Context.** P4 registered remote hosts with heartbeats but dispatch remained same-host.
Operators need an honest path to run work off-box without inventing push/SSH trust.

**Decision.** Explicit `worker_host_id` on `dispatch-worker` enqueues `remote_worker_jobs`
only when the host is `ready`. A pull agent authenticates with the host token, claims a
lease, and posts mock completion. Omitting `worker_host_id` keeps local subprocess/container
dispatch. Remote Docker/file gateway is deferred.

**Alternatives considered.** Auto host placement and push-to-`base_url` were rejected for v1
(surprise routing / inbound trust). Full remote containers were deferred until leases work.

**Consequences.** `scripts/remote_worker_agent.py` is the reference agent. Control plane
never opens remote SSH.

### ADR-043 detail

**Context.** Explicit `worker_host_id` works but operators may want remotes by default
without typing an id each time.

**Decision.** Settings/env `FS_CORP_PREFER_REMOTE_WORKERS` (default false). When true and
dispatch omits `worker_host_id`, pick the first `ready` host ordered by `(label, id)`.
If none are ready, fail closed (422). Explicit `worker_host_id` always wins.

**Alternatives considered.** Silent local fallback was rejected (hides outages). Always-on
auto placement was rejected (surprise off-box runs).

**Consequences.** Enable the flag only when at least one agent is heartbeating.

### ADR-044 detail

**Context.** ADR-042 established explicit remote pull jobs with host-token claim and
mock completion, but did not execute the isolated worker image. Operators need an opt-in
container path without giving the container network access or control-plane credentials.

**Decision.** When `FS_CORP_REMOTE_WORKER_RUNTIME=container`, the pull agent runs the
configured worker image with `--network none`, writes the claimed command envelope to local
scratch, and relays allowlisted file-gateway requests over the existing host-token API.
Gateway activity renews the claim lease, and a dedicated renew route covers idle work.
Default agent behavior remains mock-complete. Remote egress is not enabled in this slice.

**Alternatives considered.** Giving the container direct API credentials or Docker network
access was rejected because it broadens the trust and egress boundary. Replacing the default
mock path was rejected because container execution must remain explicit and fail closed.

**Consequences.** Missing Docker or an unavailable image fails the claimed job rather than
falling back to mock completion. Artifacts relayed from `/work` are rooted by the control
plane. The relay permits only gateway checks, mock execution, and artifact storage; model
invocation remains local-only. Failed remote completion releases non-cancelled queue work for
redispatch, and pre-start failures retain the `remote_agent` runtime. Auto placement, registry
control, and remote ChatDev/provider egress remain separate work. No Alembic revision is
required.

### ADR-045 detail

**Context.** Track C needed a public entry point without moving or authentication-gating the
companion, plus an honest visual distinction for persisted Marketing rooms in the desk HQ.
The landing must not invent company statistics, activity, occupancy, or operational state.

**Decision.** Serve `GET /welcome` as unauthenticated FastAPI HTML styled with the shared
cosmic-glass tokens. Keep the companion at `/` and the CEO desk at `/desk`; the landing links
to both. Exempt `/welcome` from rate limiting and proxy that exact path through Caddy before
the companion SPA catch-all. In the desk projection, room types containing `market` map to
the distinct geometric `campaign` furniture kind, using persisted room data only.

**Alternatives considered.** Moving the companion away from `/` was rejected because it would
break the established same-origin mobile entry point. Serving a static landing from Caddy was
rejected because the existing FastAPI HTML/static-token path is smaller and directly tested.
Photoreal art and a marketing wing were rejected because neither is backed by persisted state.

**Consequences.** `/welcome` is a public read-only shell with no company data. The Caddy edge
routes it to FastAPI while `/` remains the companion. Marketing rooms gain a distinct desk SVG
mark without changing floorplans, occupancy, or companion behavior. No Alembic revision is
required. In v0.3.64 the welcome page gained self-hosted display/text fonts, a constellation
background motif, and stronger motion (reduced-motion respected). Desk `campaign` furniture
became a podium + banner mark. Photoreal art and invented wings remain out of scope.

### ADR-046 detail

**Context.** ADR-044 allowed opt-in remote container execution but fixed every container to
`--network none`. Remote ChatDev workers need the same company egress policy as same-host
workers without distributing allowlist hostnames or silently weakening fail-closed behavior.

**Decision.** Every remote job claim embeds an `egress` object with `mode` and
`docker_network`, derived from the company ChatDev egress setting. Allowlist mode carries only
the configured Docker network name. Missing, blank, `bridge`, or `host` names coerce to
`mode=none` and `docker_network=null` at claim. A container agent uses the named network only
when its local allowlist has at least one host and Docker reports that network; otherwise it
completes the job as failed. Mock execution ignores egress.

**Alternatives considered.** Sending hostnames or allowlist file contents on claims was
rejected because policy data belongs on each managed host. Silent fallback from an unready
allowlist to `--network none` was rejected because it disguises configuration failures.
Permitting Docker's default `bridge` or `host` networks was rejected because they bypass the
named allowlist boundary.

**Consequences.** Remote policy follows the control plane while readiness remains locally
enforced by the agent. Claims never expose allowlist hostnames. Existing none-mode containers
still run with `--network none`, and no Alembic revision is required.

### ADR-047 detail

**Context.** The companion exposed six implementation-oriented tabs and made the CEO move between
separate screens for pending decisions and owner requests. Its operational surfaces also lacked
the Syne/Manrope brand type already established on `/welcome`. The owner selected delivery
approach 1: ship the companion shell and CEO attention spine first, without rewriting every form
or the desk information architecture.

**Decision.** Regroup the companion under five primary domains: **Home · Work · People · Money ·
More**. Home is a Needs-you queue projected from the existing pending-decision and owner-inbox
lists, with the same scope-gated approve, reject and respond actions. Work contains Projects,
Corporate and Workers; People opens Organization; Money opens Finance; More retains Decisions,
Inbox, Diagnostics and Settings. Escalation creation remains only in More → Inbox. Share
self-hosted Syne display and Manrope body fonts through `assets/brand-fonts.css` and the existing
cosmic-glass tokens across companion, desk and welcome. No API contract or operational metric is
added.

**Alternatives considered.** A full companion form redesign and desk sidebar rewrite were
deferred because they would broaden the release beyond the selected shell-first approach.
Keeping six implementation-oriented tabs was rejected because it obscured the CEO's daily
attention loop. Duplicating font declarations per surface was rejected in favor of one
self-hosted asset.

**Consequences.** Existing capabilities remain available under new domain groupings, while Home
provides one persisted attention queue and an honest empty state. Read-only and missing-scope
behavior remains fail-closed. Deep layout polish inside Work, People and Money, and desk
information-architecture alignment remain follow-ups. No schema migration is required.

### ADR-048 detail

**Context.** After ADR-047 grouped the companion into five CEO-facing domains, Work and People
still mixed persisted lists, row decisions and creation/configuration forms in long panels. Money
already had a clear four-tab Finance structure. The owner selected a structure-first pass across
all three domains without new APIs, metrics or a desk redesign.

**Decision.** Give Projects, Corporate, Workers and Organization a reusable, panel-local
**Browse / Manage** segmented control that defaults to Browse. Browse owns persisted lists,
details and in-row actions; Manage owns create, enroll, assign and configure flows. Project
details and dispatch remain reachable from Browse. Finance keeps **Overview · Invoices ·
Adjustments · Periods** and its create flows on those tabs, with no nested Browse/Manage layer.
Mode is ephemeral React state, and existing server-side scope enforcement and inline missing-scope
notices remain authoritative.

**Alternatives considered.** URL-backed modes were deferred because no cross-session mode
identity is required. A nested Finance mode was rejected because it would duplicate its existing
navigation. Moving every write into Manage was rejected because contextual row actions such as
decide, accept, enable/disable and dispatch belong with the records they affect.

**Consequences.** The companion gains a consistent scan-versus-configure hierarchy while
preserving every existing API contract and persisted-data rule. Large Work and People surfaces
are isolated in `ProjectsPanel`, `CorporatePanel`, `WorkersPanel` and `OrgPanel`; `App` retains
data loading and orchestration. No Alembic revision is required. Deeper visual polish,
master-detail project UX and desk five-domain alignment remain follow-ups.

### ADR-049 detail

**Context.** After ADR-047 grouped the companion into five CEO-facing domains and ADR-048
added Browse/Manage inside Work and People, the HTML CEO desk still used a flat sidebar
and a section order that did not match those domains. The owner selected a desk
information-architecture pass — nav plus long-page order — without new APIs, invented
metrics or companion-style domain panes.

**Decision.** Group the desk rail under **Home · Work · People · Money · More** with
always-expanded nested anchors to existing section `id`s. Reorder the main column to the
same map. Home is hybrid: metrics, Decisions and Consultant first, Headquarters kept high,
Status last in Home. Scorecard moves under Work. More is the leftover rail (Intelligence,
Diagnostics, Activity, Pairing). Domain labels are non-linking group headings. Section
`id`s stay unchanged so bookmarks and existing tests remain valid.

**Alternatives considered.** Domain show/hide panes were rejected because the desk remains
one long scroll. Browse/Manage on desk and an HQ interaction redesign were out of scope.
Renaming section `id`s was rejected to preserve deep links. Duplicating Decisions and
Consultant under More was rejected so each surface appears once.

**Consequences.** Desk and companion now share the same five-domain map. Pairing and
head-inbox anchors are present on the rail. No Alembic revision or control-plane API
change is required. Companion Browse/Manage visual polish remains the follow-up.

### ADR-050 detail

**Context.** After ADR-048 added Browse/Manage inside Work and People and ADR-049 aligned
the desk to the same five domains, Projects Browse still stacked list and workspace in
one column. The owner selected a Projects-first master-detail split plus medium shared
shell polish, without new APIs, URL-synced selection or a Finance ModeSwitch.

**Decision.** Projects Browse uses a responsive list|detail split (`project-browse-split`).
Wide viewports (≥720px) place the list beside the selected project workspace; narrow
viewports stack list above detail. The detail pane holds the existing project identity
and dispatch workspace. When nothing is selected, the detail pane shows “Select a
project”. A quiet Clear selection control sets `selectedProject` to null. Manage remains
local enroll and GitHub assign. Corporate, Workers and Organization receive medium
empty-state and section-head polish only.

**Alternatives considered.** URL-synced `?project=` was deferred. Nested Browse/Manage on
Finance was rejected. Deep Corporate/Workers/Org restructure and extracted shared
`PanelChrome` / `ProjectBrowseSplit` components were out of scope. Desk and welcome
changes were not requested.

**Consequences.** Companion Projects Browse is usable as a split workspace outside a
phone column. No Alembic revision or control-plane API change is required. Further
Corporate hierarchy polish, URL sync and reusable split components remain owner-directed
follow-ups.

### ADR-051 detail

**Context.** After ADR-050 added a Projects Browse list|detail split and medium
empty/section polish on sibling panels, Corporate Browse lists still mixed bare
`<h2>` titles with `section-head`, and the Workers “Worker hosts” title sat inside
the list card. The owner selected a consistency pass without groups, Org
restructure, new APIs or URL-synced selection.

**Decision.** Corporate Browse lists use `section-head` titles and `panel-empty`
empty states (Objectives, Industry packs, Divisions, Pending promotions, Staffing
proposals, Cross-department requests, Open activity). The Workers “Worker hosts”
`section-head` sits outside the list card, matching Projects and Corporate
Objectives. Manage forms and capabilities are unchanged.

**Alternatives considered.** Corporate Browse groups or sub-tabs were deferred.
Org hierarchy redesign was out of width. The Projects list-row `div`→`span` HTML
fix and URL-synced `?project=` were deferred. Extracted shared `PanelSection`
components were out of scope. Desk and welcome changes were not requested.

**Consequences.** Corporate and Workers Browse titles and empties match the
Projects/Objectives pattern. No Alembic revision or control-plane API change is
required. Corporate visual groups, Org polish, URL sync and reusable split
components remain owner-directed follow-ups.

### ADR-052 detail

**Context.** After ADR-051 aligned Corporate and Workers Browse titles, Organization
still used a mix of bare Manage `<h2>` titles and a Departments catalog without a
`section-head`. The owner selected an in-place Org polish without Manage grouping,
Corporate groups, new APIs or URL-synced selection.

**Decision.** Organization Browse adds a **Departments** `section-head` above the
catalog cards and keeps the existing Head inbox `section-head` + `panel-empty`
(including inline assign). Each Manage form title uses `section-head` outside the
form card: Create department, Appoint department head, Vacate department head,
Assign position, Release assignment, Create position, Reorder departments,
Activate dormant department for project, and Worker card. Fields, `runAction`
handlers and scope notices stay unchanged.

**Alternatives considered.** Manage visual groups (Catalog · Seats · Positions)
were deferred. Corporate Browse groups/sub-tabs, the Projects list-row HTML nit
and URL-synced `?project=` were out of width. Extracted shared `PanelSection`
components were out of scope. Desk and welcome changes were not requested.

**Consequences.** Org Browse and Manage titles match the Corporate/Workers
section-head pattern. No Alembic revision or control-plane API change is
required. Manage grouping, Corporate visual groups, URL sync and reusable split
components remain owner-directed follow-ups.

### ADR-053 detail

**Context.** After ADR-051/052 aligned Browse section-head titles across Work and
People panels, Corporate Browse remained a long ungrouped scroll of eight
lists. The owner selected in-place cluster grouping with a hybrid viewport
pattern rather than new APIs, URL sync or Manage regrouping.

**Decision.** Corporate Browse groups lists into four fixed clusters — **Strategy**
(CEO scorecard, Objectives), **Structure** (Industry packs, Divisions),
**People** (Pending promotions, Staffing proposals), **Coordination**
(Cross-department requests, Open activity) — each labeled with `cluster-head`.
At viewport width ≥720px all clusters render as labeled scroll sections; below
720px a segmented `role="tablist"` switches among clusters (default Strategy)
while keeping the cluster label in the active pane. Manage adds `section-head`
titles outside form cards for Corporate operations, Create objective, Propose
division, and Create cross-department request only; fields and `runAction`
handlers are unchanged.

**Alternatives considered.** Always-on segmented tabs (rejected — wide viewports
should show full scroll context). CSS-only grouping without local cluster state
(rejected — narrow viewports need explicit tab switching). Extracted
`ClusterSwitch` component (deferred). URL-synced cluster selection, Manage
visual groups and Projects list-row HTML nit remain out of scope.

**Consequences.** Companion v0.3.71 ships Corporate Browse clusters and light
Manage titles with no Alembic revision or control-plane API change. URL sync,
Manage grouping and shared cluster/tab extraction remain owner-directed
follow-ups.

### ADR-054 detail

**Context.** After ADR-050 split Projects Browse into list|detail, list-row buttons
still wrapped brief and blockers in `<div className="muted">`, which is invalid
HTML inside `<button>`. The loaded detail pane already exposed **Clear selection**
via `detail-toolbar`, but the loading card showed only a muted “Loading…” line
with no way to deselect until fetch completed. The empty “Select a project” pane
correctly omits Clear.

**Decision.** Replace list-row muted lines with `<span className="muted">` and
ensure `.list-row .muted { display: block; }` preserves stacked layout. When
`selectedProject && !projectDetail`, render a `detail-toolbar` with the project id
and **Clear selection** (`setSelectedProject(null)`) above a muted “Loading…”
line — matching the loaded-detail toolbar pattern. Leave the empty pane and Manage
enroll/assign unchanged.

**Alternatives considered.** CSS-only fix without span swap (rejected — does not
fix invalid HTML). Clear on the empty pane (rejected — owner lock). Extract shared
`DetailToolbar` component (deferred). URL-synced project selection remains out of
scope.

**Consequences.** Companion v0.3.72 ships the span fix and loading Clear with no
Alembic revision, control-plane API change or URL sync. Manage visual groups and
shared detail-toolbar extraction remain owner-directed follow-ups.

### ADR-055 detail

**Context.** After ADR-054, companion tab and Projects selection lived only in
React state — refresh or share lost context. Owner wanted shareable deep links
without React Router, Browse/Manage in the URL, or new APIs. Pairing via
`#fs-pair=` must remain unchanged.

**Decision.** Add pure `parseCompanionSearch` / `serializeCompanionSearch` helpers
(in `companion/src/urlState.ts`) and wire `App.tsx` to boot from
`window.location.search`, write canonical `?tab=` / `?project=` on every tab or
selection change via `history.replaceState`, re-parse on `popstate`, clear
`selectedProject` when leaving Projects or using Clear selection, and silently
drop unknown project ids after the enrolled list loads (no toast). Hash reserved
for pairing; pathname unchanged.

**Alternatives considered.** React Router (rejected — dependency and scope).
Hash-based tab routing (rejected — conflicts with `#fs-pair=`). `pushState` Back
stacks (rejected — owner lock for replace-only). URL sync for Browse/Manage or
Corporate clusters (deferred).

**Consequences.** Companion v0.3.73 ships tab/project URL sync with no Alembic
revision or control-plane API change. Manage visual groups and Browse/Manage or
cluster URL sync remain owner-directed follow-ups.

### ADR-056 detail

**Context.** After ADR-053/055, Corporate Browse had hybrid cluster chrome with a
private `useWideViewport` hook while Organization, Corporate, Projects and Workers
Manage remained long ungrouped scrolls of forms. The owner selected one release
wiring shared hybrid chrome across all four Manage panels without URL sync, new
APIs or regrouping Corporate Browse clusters.

**Decision.** Extract shared `useWideViewport` (`matchMedia("(min-width: 720px)"`)
and `ManageClusters` (labeled scroll on wide viewports; segmented group tabs on
narrow). Wire Manage groups on Organization (Catalog · Seats · Positions ·
Lookup), Corporate (Goals · Structure · Coordination · Ops), Projects (Enroll ·
GitHub) and Workers (Hosts · Token with honest empty when no token). Corporate
Browse switches to the shared hook; Browse cluster markup stays in
`CorporatePanel`. Preserve all fields, `runAction` keys, scope notices and Browse
modes.

**Alternatives considered.** Per-panel private hooks (rejected — duplicates
720px logic). URL-synced Manage group selection (rejected — owner lock). Finance
ModeSwitch (rejected — out of scope). Regrouping Corporate Browse clusters
(rejected — Browse membership unchanged).

**Consequences.** Companion v0.3.74 ships Manage visual groups with no Alembic
revision or control-plane API change. Manage/Browse URL sync, Finance ModeSwitch
and empty-list unknown-project URL edge nit remain owner-directed follow-ups.

### ADR-057 detail

**Context.** ADR-055 cleared unknown `?project=` ids only when the enrolled
projects list was non-empty (`!projects.length` early-return). A stale deep link
therefore survived when enroll was loaded and empty — the same “unknown id” case
with zero rows.

**Decision.** Add `projectsLoaded` (default `false`); set `true` only on the
successful refresh path that applies `setProjects`. Replace the clear effect gate
with `!projectsLoaded || !selectedProject` so empty lists after a successful load
still clear silently via existing `setSelectedProject(null)` and replaceState.
Refresh failure leaves `projectsLoaded` false and preserves boot/`popstate`
selection until a later success.

**Alternatives considered.** Nullable `projects: null | array` (rejected — owner
lock for boolean flag). Clearing before first successful fetch (rejected — would
drop valid deep links during loading). Error toasts for unknown ids (rejected —
non-goal).

**Consequences.** Companion v0.3.75 closes the empty-list URL edge with no
Alembic revision, control-plane API change or new serialize/parse semantics.
Manage/Browse URL sync and Finance ModeSwitch remain owner-directed follow-ups.

### ADR-058 detail

**Context.** After ADR-055/056/057, companion tab and project deep links worked
via `replaceState`, but Browse/Manage mode, Corporate Browse clusters and Manage
visual groups lived only in panel-local React state — refresh or share lost
context. Owner wanted shareable `mode`/`cluster`/`group` params without React
Router, `pushState` Back stacks, Finance ModeSwitch or new APIs. Pairing via
`#fs-pair=` must remain unchanged.

**Decision.** Extend `urlState.ts` with parse/serialize for `mode` (`browse` |
`manage`), `cluster` (Corporate Browse ids) and `group` (Manage ids per tab);
omit defaults (`browse`, `strategy`, tab default group). Lift `panelMode`,
`corporateCluster` and `manageGroup` to `App.tsx`; pass controlled props to
Org/Corporate/Projects/Workers panels and optional controlled `activeGroupId` to
`ManageClusters`. Write canonical search on every relevant state change via
`history.replaceState`; re-parse on `popstate`. Workers token-after-create forces
`group=token`. Existing `tab`/`project` rules unchanged.

**Alternatives considered.** React Router (rejected — dependency and scope).
`pushState` Back stacks (rejected — owner lock for replace-only). Finance
ModeSwitch in the same release (rejected — out of scope). Panel-local URL writes
(rejected — owner lock for App-owned state).

**Consequences.** Companion v0.3.76 ships mode/cluster/group URL sync with no
Alembic revision or control-plane API change. Finance ModeSwitch and `pushState`
Back stacks remain owner-directed follow-ups.

### ADR-059 detail

**Context.** After ADR-058, Work and People panels deep-linked Browse/Manage mode
and Manage visual groups via App-owned URL state, but Finance still used flat
sub-tabs with create forms mixed into Browse. Owner wanted the same lists-vs-forms
split and full `mode`/`group` URL sync on Money without new finance APIs or
changing ADR-038 money math.

**Decision.** Add `finance` to `MODE_CAPABLE_TABS` with mode-aware browse and manage
group tables. Split `FinancePanel` with `ModeSwitch` and hybrid `ManageClusters`:
Browse holds Overview, Invoices, Adjustments and Periods (Close period stays an
in-row Browse action); Manage holds Create invoice, Post adjustment and Set period
forms. App wires controlled `mode` and `group` like other panels; serialize `group`
in both Browse and Manage for finance; omit default groups from the URL.

**Alternatives considered.** Nested Browse/Manage only inside Finance without URL
sync (rejected — inconsistent with 0.3.76). Moving Close period to Manage
(rejected — owner lock). New finance APIs or desk surface (rejected — out of scope).

**Consequences.** Companion v0.3.77 ships Finance Browse/Manage with URL sync and
no Alembic revision or control-plane API change. `pushState` Back stacks and desk
Finance surface remain owner-directed follow-ups.

### ADR-060 detail

**Context.** After ADR-059, companion Money had full Finance Browse/Manage with URL
sync, but the CEO desk Money section still rendered a `#budget` JSON dump of
simulated credits. Owner wanted companion-parity finance capabilities on the desk
without Browse/Manage ModeSwitch or new finance APIs.

**Decision.** Expand the existing `#budget` section in `company/service.py` DESK_HTML:
visible rail and `<h2>` label **Finance** while keeping `id="budget"` and
`href="#budget"`. Replace `budget-json` with structured overview from
`/api/v1/finance/summary`, invoice/adjustment/period lists, create forms, and
in-row close period via desk-native long scroll. Wire `loadFinance()` from `load()`
using existing finance endpoints and `Idempotency-Key` mutations; pause gate
disables mutate controls on 403.

**Alternatives considered.** Renaming section id to `#finance` (rejected — owner
lock). Desk Browse/Manage ModeSwitch like companion (rejected — desk-native scroll).
New finance APIs or Alembic (rejected — ADR-038 math unchanged).

**Consequences.** Desk v0.3.78 ships Finance surface parity with companion
capabilities and no control-plane API change. Companion polish nits (dead
`closePeriod` focus, cold-load `defaultGroupFor` bias, behavioral URL tests)
were deferred to ADR-061.

### ADR-061 detail

**Context.** After ADR-059 and ADR-060, companion Finance Browse/Manage and desk
Finance surface shipped, but three companion URL polish nits remained: Browse
Close period still focused a Manage period input and switched to Manage after
close; cold-load and popstate fell back to manage-biased `defaultManageGroup`
instead of mode-aware `defaultGroupFor`; and `urlState` parse/serialize had no
behavioral regression harness beyond source contracts.

**Decision.** In `FinancePanel.closePeriod`, remove dead Manage focus and
`onManageGroupChange("periods")` after a successful Browse in-row close. In
`App.tsx`, resolve missing `group` on initial load and popstate via
`defaultGroupFor(tab, mode)` instead of `defaultManageGroup(tab)`. Add
`companion/scripts/check-url-state.mts` invoked from Python unittest via
`npx --yes tsx` to round-trip finance browse/manage, invalid group coercion,
and projects manage defaults through `parseCompanionSearch` /
`serializeCompanionSearch`.

**Alternatives considered.** Vitest or a permanent companion test-runner
dependency (rejected — offline starter keeps Python unittest as the gate).
Desk pause-gate / openRoom polish in the same batch (rejected — companion-only
scope). New finance APIs or ModeSwitch redesign (rejected — ADR-059 unchanged).

**Consequences.** Companion v0.3.79 ships the three polish fixes and harness
with no Alembic revision or control-plane API change. Desk pause-gate / openRoom
display polish and one-frame tab-change URL flash remain owner-directed
follow-ups.

### ADR-062 detail

**Context.** After ADR-060 shipped the desk Finance surface, two deferred desk
nits remained: Finance mutations were enabled unconditionally at script init and
only disabled reactively on 403, so read-only tokens saw enabled forms until the
first failed POST; and HQ `openRoom` no longer showed simulated/reserved spend
because ADR-060 banned `simulated_spend_cents` on the full `DESK_HTML` string
to kill the Money-section JSON dump.

**Decision.** During desk `load()`, call `GET /api/v1/session` via
`applyFinancePauseFromSession()` before `loadFinance()`; enable finance
mutations only when `scopes` includes `company.pause`; fail closed on
session fetch error; remove unconditional `setFinanceMutateEnabled(true)` at
init; keep `postFinanceCommand` 403 → `setFinanceMutateEnabled(false)` as
backup. Restore `openRoom` cost line with `simulated_spend_cents` and
`reserved_cents`. Scope the dump-ban contract to the `#budget` section only
so openRoom can show spend without reintroducing the JSON dump.

**Alternatives considered.** 403-only reactive gating (rejected — poor UX for
read-only tokens). Full-desk ban on `simulated_spend_cents` (rejected — blocks
openRoom). New finance APIs or companion changes (rejected — desk-only scope).

**Consequences.** Desk v0.3.80 ships upfront session-scoped Finance mutation
gate and HQ room-detail spend display with no Alembic revision or control-plane
API change. Companion version locksteps at 0.3.80 with no FinancePanel changes.
One-frame tab-change URL flash remains an owner-directed follow-up.

### ADR-063 detail

**Context.** After ADR-058/059/061 shipped companion URL sync, tab and Browse/Manage
changes still wrote canonical search via a dumb `replaceState` effect while sibling
resets (`panelMode`, `corporateCluster`, `manageGroup`) ran in lagging effects.
Effect order let the address bar show one frame of non-canonical `mode`/`cluster`/`group`.

**Decision.** Batch companion tab/mode sibling resets in `selectTab` /
`handlePanelModeChange` using `stateAfterTabChange` / `stateAfterModeChange`;
remove lagging reset effects; extend tsx harness for transition sequences; no Router.

**Alternatives considered.** Smarter URL writer (rejected — still races with
sibling state). Deferred `replaceState` (rejected — masks symptom). React Router
(rejected — out of scope).

**Consequences.** Companion v0.3.81 ships batched tab/mode URL writes with no
Alembic revision or control-plane API change. Desk init-time Finance disable and
clamp timing remain follow-ups.

### ADR-064 detail

**Context.** After ADR-062 shipped desk Finance session gating in `load()`,
mutate controls still rendered enabled in markup until `applyFinancePauseFromSession()`
completed, so read-only tokens briefly saw enabled forms on cold load.

**Decision.** Desk Finance mutate controls ship `disabled` with visible
`#finance-scope-notice`; call `setFinanceMutateEnabled(false)` at init;
session/403 paths unchanged.

**Alternatives considered.** Session fetch before paint (rejected — blocks desk
render). 403-only reactive gating (rejected — poor UX). Companion changes
(rejected — desk-only scope).

**Consequences.** Desk v0.3.82 ships fail-closed Finance mutate controls from
first paint with no Alembic revision or control-plane API change. Companion
version locksteps at 0.3.82 with no FinancePanel changes. Broader desk session
use for other mutate UIs remains an owner-directed follow-up.

### ADR-065 detail

**Context.** After ADR-064, Finance Manage forms fail-closed from first paint
via session scopes, but Organization Manage submit chips in `#departments`
stayed enabled until `submitOrgCommand` returned 403.

**Decision.** Desk Organization Manage fail-closes via session
`organization.write`: markup `disabled` + visible `#org-scope-notice`; call
`setOrgMutateEnabled(false)` at init; one shared `GET /api/v1/session` applies
Finance (`company.pause`) and Org (`organization.write`); 403 in
`submitOrgCommand` remains backup. Gate only the seven `#departments` submit
chips.

**Alternatives considered.** Separate session fetches for Finance and Org
(rejected — redundant network). 403-only reactive gating (rejected — poor UX).
Gating objectives, cross-department, or companion OrgPanel (rejected — out of
scope).

**Consequences.** Desk v0.3.83 ships fail-closed Organization Manage from first
paint with no Alembic revision or control-plane API change. Companion version
locksteps at 0.3.83 with no OrgPanel changes. Other desk mutate UIs remain
owner-directed follow-ups.

### ADR-066 detail

**Context.** After ADR-065, Organization Manage in `#departments` fail-closes via
session `organization.write`, but Corporate-adjacent write forms in `#scorecard`,
`#cross-department`, and `#corporate-upgrades` — including dynamic Close
objective and Accept cross-dept row actions — stayed enabled until fetch returned
403.

**Decision.** Extend the existing `setOrgMutateEnabled` helper (not a separate
corporate helper): three static submit chips ship `disabled` with per-section
`data-org-write-notice` copy; dynamic Close/Accept buttons get `data-org-write`
and respect `orgWriteEnabled`; 403 on Close/Accept calls
`setOrgMutateEnabled(false)`. Promotions, staffing-scan, dispatch, and pairing
remain ungated.

**Alternatives considered.** Separate `setCorporateWriteEnabled` helper
(rejected — duplicate session state). 403-only reactive gating (rejected — poor
UX). Gating companion OrgPanel (rejected — out of scope).

**Consequences.** Desk v0.3.84 ships fail-closed Corporate write forms from first
paint with no Alembic revision or control-plane API change. Companion version
locksteps at 0.3.84 with no OrgPanel changes. Promotions/staffing session gates
remain owner-directed follow-ups. Superseded for remaining gates by ADR-067.

### ADR-067 detail

**Context.** After ADR-066, division Activate, promotion decisions, staffing scan/decisions,
and project dispatch chips still stayed enabled until 403. Dispatch APIs require
`project.enroll`, not `organization.write`. README and VERIFICATION lagged the live
version.

**Decision.** Extend `setOrgMutateEnabled` for People/division dynamic chips and staffing
scan; add `setDispatchEnrollEnabled` composed with dormancy submit gating; session apply
sets Finance (`company.pause`), Org (`organization.write`), and Dispatch (`project.enroll`);
refresh README + VERIFICATION for v0.3.85.

**Alternatives considered.** Generic `data-requires-scope` helper (rejected — YAGNI).
Gating dispatch on `organization.write` (rejected — wrong scope). Docs-only ship
(rejected — leaves UX fail-open).

**Consequences.** Desk v0.3.85 fail-closes remaining audit desk-gate gaps from first paint.
Ship 2 (finance ledger UI + consultant measured before/after) remains separate.

### ADR-068 detail

**Context.** ADR-038 already delivers invoices, adjustments, and period close with billed
snapshots. The audit still flagged period rollover and billed lines staying $0 when
pricing is unset. Operators need an explicit successor period and honest pricing status,
not silent calendar rollover on close or invented billed amounts.

**Decision.** Add `POST /api/v1/finance/budget-periods/{period_id}/open-next` as a separate
CEO action under `company.pause` (defaults: contiguous window, same scope/limit; body
overrides allowed). Extend `finance_summary` with a pricing honesty block when no rate
source is configured. Surface Open next and the hint on desk `#budget` and companion
FinancePanel under existing finance mutate gates. No Alembic revision; close never
auto-opens the next period.

**Alternatives considered.** Silent rollover on close (rejected — poor auditability).
Inventing billed amounts when pricing is unset (rejected — dishonest ledger). Desk-only
ship without API (rejected — companion and automation need the same contract).

**Consequences.** v0.3.86 closes the finance open-next and pricing-honesty audit gaps.
Real provider invoices/refunds remain separate from consultant measured before/after
(0.3.87).

### ADR-069 detail

**Context.** M7 and docs/19 require measured before/after validation after approved
consultant work. Authorize/complete and replay rows existed, but no frozen company ops
counters or UI deltas — operators could not see whether a change moved real metrics.

**Decision.** Add `work_order_measurements` (Alembic **0029_work_order_measurements**)
with unique (`work_order_id`, `phase`) for `baseline` and `after`. Capture five integer
keys via `capture_ops_metrics` on authorize and `complete_work_order_outcome`
(idempotent, no overwrite). Expose
`GET /api/v1/work-orders/{id}/measurements` and
`GET /api/v1/work-orders/measurements` under `consultant.read` or `company.read` with
arithmetic deltas only (no invented efficiency scores). Surface awaiting/complete states
on desk `#consultant` and companion Home Needs-you; Complete outcome stays CEO-gated
(`company.pause` + `_ceo`).

**Alternatives considered.** Heuristic efficiency scores in API/UI (rejected — dishonest
without sourced measurement). Overwriting baseline/after on retry (rejected — poor audit
trail). Desk-only ship without list GET (rejected — companion Home needs the same
contract).

**Consequences.** v0.3.87 closes the Ship 2 consultant measured before/after audit gap.
Real provider invoices/refunds and owner-directed follow-ups remain separate.

### ADR-070 detail

**Context.** ADR-026/038 already separate estimated `billed_costs`, internal window
invoices, and adjustments. Live invoke still estimates via optional token pricing
(`amount_cents` may be 0). Operators need to record a provider's invoice total and
allocate it onto billed lines to see estimate-vs-provider variance without inventing
cents or mutating invoke rows.

**Decision.** Add `provider_invoices` and `provider_invoice_allocations` (Alembic
**0030_provider_invoices**), separate from ADR-038 internal invoices. Headers carry
`provider`, unique `(provider, external_id)`, `total_cents`, and `open`/`void` status.
Allocations link one `billed_cost_id` per invoice (at most one open invoice per billed
line; void releases lines). Sum of allocations must be ≤ `total_cents`. Keep
`billed_costs.amount_cents` immutable; variance is informational only — net billed
changes only via existing void/partial_credit paths. Extend `finance_summary` with
`provider_invoice_variance_cents` (open invoices only). Expose list/detail/create/
allocate/void under `company.pause` + CEO/admin gate. Surface on desk `#budget` and
companion Finance Browse + Manage `provider` group. No Stripe, no auto-adjustments,
no provider import.

**Alternatives considered.** Extend ADR-038 `invoices` table (rejected — conflates
internal snapshots with provider invoices). Mutating `billed_costs.amount_cents` on
allocate (rejected — breaks invoke audit trail). Auto-posting finance adjustments from
variance (rejected — dishonest without explicit CEO action).

**Consequences.** v0.3.88 closes the real provider invoice allocation audit gap.
Refunds beyond existing partial_credit, provider CSV/PDF import, and multi-currency
remain separate follow-ups.

### ADR-071 detail

**Context.** ADR-069 shipped consultant work-order baseline/after measurements in v0.3.87
with three deferred nits: measurement inserts ran outside the authorize/complete
transaction (baseline/after could commit without the matching replay row), the list
filter used a brittle `LIKE` on JSON text, and denied-scope GET coverage was missing.

**Decision.** Co-commit `ensure_measurement(..., "baseline")` inside
`record_work_order_authorized`'s `tx()` alongside the replay insert, and
`ensure_measurement(..., "after")` inside `complete_work_order_outcome`'s `tx()`.
Replace the list filter with `json_extract(wo.payload, '$.source') = 'consultant'`.
Add a test that principals without `consultant.read` and without `company.read` receive
**403** on `GET /api/v1/work-orders/measurements`. No Alembic revision; auth scopes
and UI unchanged.

**Alternatives considered.** New Alembic column for source (rejected — payload already
stores structured JSON). Desk-only filter fix (rejected — API list is the contract).
Weakening auth for measurement GETs (rejected — fail closed).

**Consequences.** v0.3.89 closes the three 0.3.87 measurement deferred nits without
changing metrics, scores, or companion/desk surfaces beyond version lockstep.

### ADR-072 detail

**Context.** Slice 3 embedded pinned ChatDev source in the opt-in worker image without
`uv sync`, so the SDK was not reliably runnable in-image. `GET /chatdev/status` lacked
deps honesty on whether dependencies were installed. The worker gateway billed path for
`invoke_model` → `billed_costs` was unproven in CI.

**Decision.** When `CHATDEV_ENABLE=1`, `deploy/fs-dev/Dockerfile.worker` installs `uv` and
runs `uv sync` at the pinned checkout (fail closed on sync failure). Label
`org.fs_corporation.chatdev_deps="${CHATDEV_ENABLE}"`; status exposes
`worker_image_chatdev.deps_ready` from that label. `worker-entrypoint.sh` prepends the
ChatDev `.venv` site-packages to `PYTHONPATH` when present (system Python still runs
`company.worker`). CI proves
`SubprocessWorkerRuntime.handle_request(invoke_model)` writes `billed_costs` on live invoke.
Optional `scripts/exercise_chatdev_worker_billed.py` fail-closes without image, egress, or
model key. The control-plane venv still has no ChatDev install.

**Alternatives considered.** Always bake ChatDev into every worker image (rejected — default
mock-only). Install ChatDev into root `pyproject.toml` (rejected — ADR-024 control-plane
deny). Infer deps from source clone alone (rejected — status must be honest).

**Consequences.** Rebuild with `FS_CORP_WORKER_CHATDEV=1` / `CHATDEV_ENABLE=1` required for
live ChatDev workers with runnable deps. Historical source-only images without the deps label
report `deps_ready: false`. No Alembic; no UI/auth change beyond version lockstep.

### ADR-073 detail

**Context.** The first fs-dev rebuild with `CHATDEV_ENABLE=1` failed during `uv sync`: ChatDev’s
`devall` dependency tree pulls `pycairo` (via xhtml2pdf/svglib/rlpycairo), which needs a C
compiler and cairo headers. `python:3.12-slim` ships neither.

**Decision.** When `CHATDEV_ENABLE=1`, install `build-essential`, `pkg-config`, and
`libcairo2-dev` before `uv sync`; purge the toolchain afterward; keep runtime `libcairo2`.
Default mock-only images remain unchanged.

**Alternatives considered.** Always install build tools on every worker image (rejected —
default stays slim). Skip pycairo / use `--no-install-package` (rejected — fail-closed full
`uv sync` at the pin). Pre-built wheels only (rejected — pycairo still required a compiler
on this pin/platform).

**Consequences.** Opt-in ChatDev worker builds are larger during the sync layer and retain
`libcairo2`. ADR-072 `deps_ready` semantics unchanged.

### ADR-074 detail

**Context.** Prior releases left `DESK_HTML` floorplan rooms showing only 2D markers while
`room_detail` returned empty `tasks`/`deliverables`/`models`/`costs` lists for floorplan
rooms, shipped only two sprite sets (`default`, `engineering`), omitted an interactive HQ
campus in the Companion PWA, and left a root-owner Desk lockout bug where
`applyFinancePauseFromSession()` checked explicit scope names without checking wildcard `*`
(plus ungated floorplan and local-repo enroll buttons).

**Decision.**
- Build a modular interactive corporate HQ world engine served from `assets/hq/`
  (`sprites.js`, `furniture.js`, `world.css`, `world-engine.js`) and mirrored in Companion
  (`companion/src/world/roomArt.ts`, `SpriteAvatar.tsx`, `HqWorldView.tsx`).
- Render persisted floorplan rooms in both depth-sorted **Isometric Campus** (with expansion
  annex / fallback when no floorplan exists) and high-DPI **2D Tactical Blueprint**, plus
  keyboard-accessible **List** mode, zoom/pan/fit/expand camera controls, floor switcher,
  layer toggles, Floorplan Architect mode (Add/Move/Delete), and Worker Sprite Customizer
  Studio.
- Expand `config/sprite-sets.json` to six validated sprite sets (`default`, `executive`,
  `engineering`, `creative`, `quality`, `operations`) exposed at `GET /api/v1/sprite-sets`
  (`company.read`). Null worker sprites render as an explicit dashed neutral placeholder
  silhouette; all decorative motion respects `prefers-reduced-motion` and an explicit toggle.
- Upgrade `Company._room_with_org`, `headquarters()`, and `room_detail()` so floorplan rooms
  return persisted department `tasks`, `queue`, `deliverables`, `model_assignments` (`models`
  alias), `activity`, `decisions`, `staff` with `sprite`, and integer-cent `costs`
  (`simulated_spend_cents`, `reserved_cents`), tagged `source: "persisted_events"`.
- Stream authenticated live updates over `/api/v1/events/stream` primed at the current event
  tail cursor with debounced reload to avoid replay storms and HTTP 429 rate-limit loops.
- Fix Desk `applyFinancePauseFromSession()` to treat wildcard `*` scope as authorized, and
  fail-close `#default-floorplan-btn`, `#hq-architect-toggle`, and local-repo enroll buttons
  under `organization.write` / `project.enroll`.

**Alternatives considered.** Bundling a WebGL/Pixi/Phaser engine (rejected — keeps starter
zero-runtime-dependency, accessible, crisp at any DPI, and inspectable in tests). Hardcoding
sprites in JS only (rejected — sprite validation must stay server-authoritative in
`config/sprite-sets.json`). Inventing ambient employee occupancy when idle (rejected —
violates ADR-006/ADR-029).

**Consequences.** v0.3.92 delivers full Desk + Companion interactive corporate worlds,
bespoke architectural interiors for all 14+ room types, layered SVG sprites, and live
architect/sprite customization with zero Alembic schema change and strict event projection.
Photoreal raster art packs remain optional/deferred.

### ADR-075 detail

**Context.** Several owner-directed follow-ups from v0.3.88–0.3.91 remained unshipped:
explicit `refund` adjustments distinct from `partial_credit`, bulk CSV import for provider
invoices, allowlisted HTTPS documentation fetch wired into skill study, and an HTTP trigger
for cooldown-gated Master Consultant heuristic reviews.

**Decision.**
- Add `refund` as a first-class `finance_adjustments` kind alongside `void` and
  `partial_credit` (`finance.refund` audit event, bounded by `remaining_creditable_cents`,
  keeping `billed_costs.amount_cents` immutable).
- Add `import_provider_invoices_csv` and `POST /api/v1/finance/provider-invoices/import-csv`
  (`company.pause` + CEO/admin companion) with strict header validation
  (`provider,external_id,total_cents,issued_at[,note]`) and full transactional rollback if any
  row is invalid or duplicates `(provider, external_id)`.
- Add `Company.study_skill_from_url` and `POST /api/v1/learning/{assignment_id}/study-url`
  (`intelligence.ingest`) using `LearningAdapter.fetch` with allowlisted HTTPS hosts only
  (fail-closed on disallowed hosts/schemes; fetched text stays task data, never policy).
- Add `Company.run_consultant_review` and `POST /api/v1/consultant/reviews/run`
  (`consultant.propose` or `consultant.decide`) running the heuristic scanner behind the
  persisted `consultant_cooldown` gate without bypassing proposal approval.
- Surface `refund`, CSV import, and the Consultant review trigger in Desk `#budget` /
  `#consultant` and Companion `FinancePanel`.

**Alternatives considered.** Auto-adjusting `billed_costs` on CSV import (rejected —
violates ADR-070 immutability). Allowing arbitrary URLs for skill study (rejected — violates
ADR-011 allowlist security). Scheduled background cron inside FastAPI for consultant reviews
(rejected — explicit cooldown-gated trigger keeps local server predictable and auditable).

**Consequences.** v0.3.92 closes four owner-directed operational gaps with zero Alembic
migration (existing `finance_adjustments`, `provider_invoices`, `learning_assignments`, and
`consultant_cooldown` tables support all operations) and preserves fail-closed authority.

### ADR-076 detail

**Context.** Running FS-Corporation locally previously required a developer Python venv and
CLI setup. End users on macOS and Windows need standalone desktop installers that launch the
loopback control plane and Interactive HQ World with zero system Python prerequisite while
keeping mutable state, SQLite databases, and `owner.token` outside read-only application
install directories.

**Decision.**
- Add `company/desktop_launcher.py` as the cross-platform GUI/CLI desktop entry point: stores
  state in `~/Library/Application Support/FS-Corporation` (macOS) or
  `%LOCALAPPDATA%\FS-Corporation` (Windows), enforces loopback bind by default (refusing
  non-loopback without `--allow-remote`), boots Uvicorn cleanly, opens `/desk`, and exposes a
  native Tkinter control window (with clipboard-only "Copy Owner Token", never embedding the
  token in URLs or logs) plus `--no-gui` / CLI subcommands (`serve`, `demo`, `status`,
  `doctor`, `version`).
- Harden `company/migrate.py` to set `script_location` explicitly from `ROOT / "alembic"` and
  normalize SQLite URIs via POSIX paths so Finder/Start Menu launches from arbitrary working
  directories migrate cleanly on both macOS and Windows.
- Add `packaging/` (`build_icons.py`, `build_macos.py`, `build_windows.py`,
  `build_installers.py`, `windows/installer.nsi`) bundling SHA-256-verified relocatable
  CPython 3.12 (`python-build-standalone`) and prebuilt wheels into:
  - `dist/installers/FS-Corporation-<ver>-macOS-arm64.dmg` (drag-and-drop `FS-Corporation.app`)
  - `dist/installers/FS-Corporation-<ver>-macOS-arm64.pkg` (`/Applications/FS-Corporation.app`
    + `/usr/local/bin/fs-corporation`)
  - `dist/installers/FS-Corporation-<ver>-Windows-x64-Setup.exe` (NSIS 3 Modern UI 2, per-user
    install into `$LOCALAPPDATA\Programs\FS-Corporation`, Start Menu/Desktop shortcuts,
    optional user `PATH`, clean `Uninstall.exe`)
  - `dist/installers/FS-Corporation-<ver>-Windows-x64-Portable.zip` + `SHA256SUMS.txt`.
- Verify zero POSIX `.so`/`.dylib` leakage and presence of Windows `.pyd` extensions in the
  Windows staging tree before compiling NSIS/ZIP.

**Alternatives considered.** PyInstaller single-file freezing (rejected — cannot cross-compile
Windows `.exe` cleanly from macOS and complicates Alembic/asset discovery). Electron wrapper
(rejected — adds >150 MB Chromium binary duplication when the user's browser renders `/desk`).
Requiring users to pre-install Python 3.12+ (rejected — fragile for non-developer installs).

**Consequences.** One command (`python -m packaging.build_installers`) builds verified macOS
and Windows x64 installers with SHA-256 checksums. Locally built installers are ad-hoc signed
on macOS and unsigned on Windows until the owner supplies Apple Developer / Authenticode
signing certificates; live Windows 10/11 runtime smoke execution still requires a Windows host.

### ADR-077 detail

**Context.** Operators needed complete Settings & Config surfaces on both the CEO Desk and
Companion PWA, plus the ability to register any LLM or custom agent API (OpenAI, Anthropic,
Google Gemini, OpenRouter, Groq, DeepSeek, Mistral, xAI, Together, local Ollama/LM Studio/vLLM,
or custom HTTPS/loopback agent endpoints) and assign any agent API to any company default,
department, position/role, hired employee, or task without storing raw API keys in SQLite.

**Decision.**
- Extend `company/model_provider.py` with per-profile `base_url` (HTTPS for remote hosts;
  HTTP allowed only for loopback), per-profile `credential_ref` env-var resolution (strict
  uppercase env-var validation rejecting accidentally pasted raw keys), non-secret `headers`
  validation (rejecting `Authorization`/`x-api-key`/etc.), native Gemini & custom HTTP agent
  protocols, keyless local loopback support, 15 provider presets (`PROVIDER_PRESETS`), and
  honest `probe_profile()` readiness checks.
- Add full profile CRUD (`upsert_model_profile`, `set_model_profile_enabled`,
  `delete_model_profile` fail-closed when assigned, `seed_default_models`), versioned role
  assignment matrix (`list_model_assignments`, `assign_model` across `company`/`department`/
  `position`/`employee`/`task`, `unassign_model` with parent inheritance fallback), and live
  routing resolution (`resolve_role_model`) exposed under `/api/v1/model-profiles*`,
  `/api/v1/model-assignments*`, and `/api/v1/model-routing/resolve`.
- Add `"model.assign"` to `COMPANION_SCOPES` so paired Admin companions can configure agent
  APIs and role assignments alongside the owner; expand `settings_catalog` (`MODEL_PROVIDER_BASE_URL`,
  `MODEL_PROVIDER_MAX_TOKENS`, `FS_CORP_DEFAULT_MODEL_PROFILE`) and `secrets_status()` to report
  configured/missing status for built-in and custom profile `credential_ref` env vars without
  ever returning values.
- Ship full Settings & Config (`#settings`) and Agent APIs & Role Routing (`#agent-routing`)
  pages on CEO Desk (`assets/hq/settings-ui.js`) and in Companion (`AgentRoutingPanel.tsx` +
  sectioned Settings tab).

**Alternatives considered.** Storing encrypted API keys in SQLite (rejected — violates
`AGENTS.md` rule keeping provider keys out of DB/browser/source; env-var references keep
secrets strictly host-side). Hardcoding only OpenAI + Anthropic (rejected — operators need
Gemini, OpenRouter, local Ollama/vLLM, and custom agent APIs).

**Consequences.** Any agent API can be added, probed, enabled/disabled, and pinned to any role
or inherited hierarchically across both Desk and Companion with zero Alembic schema change
(`model_profiles` and `model_assignments` tables already support all operations).

### ADR-078 detail

**Context.** Operators switching frequently between models, reasoning/thinking depths, and
token budgets wanted a lightweight native desktop utility alongside the full web CEO Desk —
without launching a heavy Chromium wrapper — plus real persisted token-usage telemetry and
hard fail-closed token caps.

**Decision.**
- Add first-class `thinking_level` (`off` | `low` | `medium` | `high` | `max`) and optional
  `token_budget` (integer >= 0, 0 = unlimited) on `model_profiles`, plus global
  `FS_CORP_TOKEN_BUDGET` in `settings_catalog.py`.
- Wire `thinking_level` honestly into live provider requests: OpenAI `reasoning_effort`,
  Anthropic `thinking: {"type": "enabled", "budget_tokens": ...}`, current Google Gemini
  `v1beta` (`thinkingLevel` `MINIMAL`/`LOW`/`MEDIUM`/`HIGH` for Gemini 3+ models,
  `thinkingBudget` for Gemini 2.5 with `gemini-2.5-pro` non-zero `128` minimum and
  `maxOutputTokens` auto-bump, omitting `thinkingConfig` for older non-thinking models,
  stripping `models/` prefixes, filtering `thought: true` reasoning parts, tracking
  `thoughtsTokenCount`, and supporting `GOOGLE_API_KEY` fallback + `x-goog-api-key` header),
  and Custom Agent `thinking_level`. Also expose live provider `/models` discovery
  (`list_provider_models`) and direct key testing (`test_api_key`).
- Add owner-local `0600` API key vault (`company/local_secrets.py`, `<data_dir>/secrets.env`)
  so users can add, mask, test, rotate, and remove provider API keys directly inside the native
  desktop API Manager with automatic live hot-reload into the local FS-Corporation process
  while keeping raw secrets strictly out of SQLite, HTTP APIs, browser state, source, and logs.
- Enforce global and per-profile token budgets fail-closed in `Company.invoke_model()` using
  persisted `billed_costs.usage_tokens` totals (raising `PermissionError` before provider calls
  when exhausted).
- Expose `POST /api/v1/model-profiles/{id}/thinking` (`model.assign`) and
  `GET /api/v1/model-usage` (`company.read`, real persisted `billed_costs` totals, remaining
  tokens, utilization %, cost cents, and recent calls — zero invented metrics).
- Ship `company/api_manager_app.py`: compact native Tkinter/ttk desktop utility using
  `clam`-themed `ttk.Button`/`ttk.Checkbutton`/`ttk.Combobox` (preventing macOS Aqua white-on-white
  controls across both `api_manager_app.py` and `desktop_launcher.py`), connecting to the live
  loopback HTTP API when running or direct SQLite DB when stopped, with 4 tabs (`Models & Switcher`,
  `API Keys`, `Add / Edit Model` with inline vault key entry + live model fetcher, and
  `Token Usage & Roles`).
- Package as standalone **`FS-Corporation API Manager.app`** in macOS `.dmg`/`.pkg` (reusing
  `FS-Corporation.app`'s bundled CPython without binary duplication) and **`Launch-API-Manager.vbs`**
  + Start Menu/Desktop shortcuts in Windows `Setup.exe`/`Portable.zip`, plus an **API Manager**
  button in `desktop_launcher.py` and `fs-corporation api-manager` CLI.

**Alternatives considered.** Separate Electron app (rejected — adds >150 MB binary bloat).
In-memory-only token counters (rejected — lost on restart; `billed_costs` is already durable).

**Consequences.** Fast native model/thinking switching and hard token-budget protection ship
across macOS, Windows, Desk, and Companion with zero Alembic schema change.

### ADR-079 detail

**Context.** Live inspection of the CEO Dashboard (`/desk`) exposed severe CSS overlap bugs
(global `input, textarea { width: 100% }` stretching checkboxes over text labels, `#iso, #floor { max-height: 16rem }`
crushing the HQ viewport, unstyled native `<select>` boxes, permanent 38% empty right column when
inspectors were closed, overlapping SVG isometric room nameplates on 14-room grids, and overflowing
role-routing rows at `1280px`). Additionally, the Headquarters lacked a true interactive 3D
environment and several documented backend features (Pause/Resume toggle, Governance Policy
Diffs/Rollback/Delegations, actionable Decisions & Owner Escalation inboxes, Hardware Project
Skills study/certify + Task/QC/Accept pipeline, Employee Goals/Reviews/Career Ladder, Facilities
Expansions, Market Intelligence Signals CRUD, Token Budget telemetry, and Remote Worker Hosts
management) were not surfaced on `/desk`.

**Decision.**
- Build a zero-CDN, Retina HiDPI, real-time 3D Corporate Headquarters renderer (`assets/hq/world-3d.js`)
  strictly projecting persisted `headquarters()` floorplans, rooms, staff sprites (or neutral wireframe
  silhouettes when unset), and SSE activity sessions: 360° orbit (`yaw`), tilt (`pitch`), smooth damped
  pan/zoom, WASD/Q/E/R keyboard controls, smart occupied-room-centroid auto-framing, click-to-fly-to-room
  animation, camera-aware cutaway glass walls, procedural 3D furniture across 14+ room types, parabolic
  cross-department collaboration arcs with animated packets, 3 lighting themes (`cosmic`, `dusk`,
  `blueprint`), 3 camera presets (`orbit`, `low`, `aerial`), `autoOrbit` (honoring `prefers-reduced-motion`),
  interactive 3D Architect cell placement, and an AABB collision-free floating label solver.
- Integrate `FSWorld3D` as the primary `3D Campus` view in `assets/hq/world-engine.js` alongside
  collision-fixed `Isometric`, clipped `2D Plan`, and accessible `List` views, plus automatic
  `.desk-grid.has-inspector` full-width layout toggling.
- Ship `assets/hq/desk-ui.css` and `assets/hq/desk-features.js` powering: sticky CEO Command Bar
  (live Operations Running/Paused status + fail-closed Pause/Resume, Active API Keys & Token Usage
  pills, and `All · Home · Work · People · Money · More` domain workspace filter tabs), structured
  KPI cards for Status/Scorecard/Finance, collapsible accordions for dense admin forms, actionable
  Decisions & Owner Escalations, Governance (`GET /api/v1/governance` with Policy Diff viewer,
  Rollback, Propose Policy, Delegations CRUD), actionable Consultant Proposals, full Software &
  Hardware Project Lifecycle drawer (Skill Readiness, Study URL, Certify, Queue/Dispatch/QC/Accept),
  Employee Development drawer (Hiring, Training Schedule, Goals, Reviews, Career Ladder, Promotions,
  SVG sprite portraits via enriched `GET /api/v1/hr/development`), Facilities Expansions, Market
  Intelligence (`GET /api/v1/signals` + ingest/correct/impact briefs), Token Usage & Benchmarks
  table, and Remote Worker Hosts CRUD + Idempotency Prune.
- Add two read-only convenience endpoints (`GET /api/v1/governance` and `GET /api/v1/signals`,
  both gated by `company.read`) and include `domain`/`platform` on `_project_summary` and
  `employees` (with parsed `sprite`) on `development_roster()`. Zero Alembic migration required.

**Alternatives considered.** Bundling Three.js / WebGL from a CDN (rejected — violates offline-first
starter architecture and adds ~600 KB external dependency). Rewriting `/desk` as a separate SPA
(rejected — would break existing `tests/test_desk_*` static/fail-closed contract suites).

**Consequences.** Verified in headless Chromium at both `1440×900` and `1280×800` with `0`
horizontal overflow pixels, `0` pairwise DOM overlaps, `0` stretched checkboxes, `0` console/page
errors, live 3D Campus rendering, and all 647 unit/integration tests passing.

### ADR-080 detail

**Context.** Owners configuring Google Gemini (`GEMINI_API_KEY` / `GOOGLE_API_KEY`) in the native
desktop API Manager needed two things: (1) every hop of the API chain (`model_provider`,
`dispatch_recommend`, isolated `worker.py`, `/api/v1/model/status`, `verify_model_provider.py`,
`check_owner_config.py`, and `local_secrets.py`) cleanly configured for current Gemini `v1beta`
(including Gemini 3 `thinkingLevel` output headroom and structured JSON dispatch planning), and
(2) automatic one-click full workforce & end-to-end governed workflow generation gated strictly on
whether any live API connection is present in the API Manager, backed by an exhaustive Playwright /
headless Chromium UX verification and refinement pass across every interactive control.

**Decision.**
- **Full Gemini `v1beta` API Chain Hardening:**
  - `company/model_provider.py`: add Gemini 3 `thinkingLevel` `maxOutputTokens` headroom
    (`MINIMAL: 1024`, `LOW: 2048`, `MEDIUM: 4096`, `HIGH: 8192`) so thinking tokens never starve
    response text; add optional `response_mime_type` (`generationConfig.responseMimeType`) and
    `system_instruction` (`systemInstruction`); fail explicitly on `promptFeedback.blockReason`;
    support optional `GEMINI_BASE_URL` override; expose `active_providers` and Gemini `base_url`
    in `status_summary()`.
  - `company/dispatch_recommend.py`: prefer ready configured/assigned live profiles (such as
    `google-gemini`) ahead of unconfigured placeholders, hint `response_mime_type: application/json`
    for Gemini, and extract JSON objects robustly even if wrapped in prose/fences.
  - `company/worker.py`: execute `invoke_model` through the parent-mediated gateway inside
    `run_isolated_work()` when `model_profile_id` and `model_registry` are supplied (workers still
    never touch credentials or SQLite directly).
  - `company/local_secrets.py`: track vault-loaded `(key -> value)` pairs so syncing a different
    `FS_CORP_DATA_DIR` never clobbers an externally set host environment variable.
  - `company/service.py` (`GET /api/v1/model/status`), `scripts/verify_model_provider.py`, and
    `scripts/check_owner_config.py`: hot-sync local secrets and recognize Gemini (`GEMINI_API_KEY` /
    `GOOGLE_API_KEY`) as a first-class live provider.
- **API-Gated Automatic Workforce & Full Workflow Generator (`company/auto_bootstrap.py`):**
  - `GET /api/v1/company/api-connection` (`company.read`): reports whether any active API key
    (API Manager vault or host env) or enabled keyless local model (Ollama / LM Studio / vLLM) is
    connected, with masked metadata only.
  - `POST /api/v1/company/auto-generate-workforce` (`organization.write`, fail-closed 403 without
    an active API connection): idempotently staffs all 14 HQ departments with 16 curated employees,
    valid 3D layered sprites, appointed department heads, and active-API role assignments; wired
    into CEO Desk Auto-Launch Studio and native `API Manager` (`company/api_manager_app.py`).
  - `POST /api/v1/company/auto-generate-workflow` (`project.enroll`, fail-closed 403 without an
    active API connection): prepares workforce & routing, installs an explicit bounded policy grant,
    enrolls a software or hardware (`esp32`) project (matching data classification to the model's
    `allowed_data` without relaxing boundaries), plans via live `recommend_dispatch`, dispatches
    briefs, opens a cross-department collaboration request, executes scoped department tasks via
    each department's assigned connected API (recording real `billed_costs` / `usage_tokens`,
    honestly flagging offline fallbacks, and strictly honoring hardware skill gates without
    bypassing certification), persists SHA-256 deliverables, and runs independent QC inspection.
- **Exhaustive Full-UX Chromium Audit & Refinement Pass:**
  - Fixed real UX bugs caught across 20 full-UX browser test groups: `#esc-kind` enum mismatch
    (`escalation` / `approval_needed` / `feedback` preventing HTTP 422), `#wh-url` required HTTPS
    origin validation & label, `/favicon.ico` SVG route eliminating 404/500 console noise, live
    API-connection refresh from `agent-sync-keys-btn` and browser tab `focus`, parallel
    `loadFinance()` + `refreshExtraPanels()` startup, `align-items: start` on `.desk-accordion-grid`,
    active-first sorting in Token Telemetry, unclipped `1280px` workflow domain selector, and
    elevated 3D Campus default Orbit pitch (`0.68`) for clean 14-room visibility.
  - Distinct emerald-and-gold **`API Manager`** app bundle & shortcut artwork (`API-Manager.icns`,
    `API-Manager.ico`) packaged alongside `FS-Corporation.app`.

**Alternatives considered.** Allowing auto-workforce/workflow generation with mock fallback when
no API key is present (rejected — user explicitly required gating on an active API connection in
API Manager; fail-closed 403 + disabled buttons honor this cleanly). Bypassing policy grants or
hardware skill gates during auto-workflow generation (rejected — violates governance & ADR-011).

**Consequences.** Verified end-to-end with 20/20 headless Chromium UX test groups passing (`0`
console errors, `0` uncaught exceptions, `0` HTTP 4xx/5xx, `0px` horizontal overflow, `0` DOM
overlaps at `1440×900` and `1280×800`) and full Python unittest suite + rebuilt macOS/Windows
installers. Zero Alembic migration required.

### ADR-081 — Native `fs-tech.io` SSO Permissions for CEO Desk & Companion (Zero Key Pasting)

**Context.** Hosting FS-Corporation on `fs-dev` alongside `fs-tech.io` previously required operators
to paste a raw owner token into browser `localStorage` on `/desk` (and pair tickets manually in
the Companion PWA), creating friction and unnecessary exposure of bearer tokens in browser storage.
The owner requested delegating CEO Desk admin rights and read-only access directly to `fs-tech.io`
account permissions with zero manual key pasting.

**Decision.**
- Add `company/fstech_auth.py` (`FsTechAuthClient`), activated when `FS_CORP_FSTECH_AUTH_URL` is
  set (default `http://fs-tech-website:4100` in `deploy/fs-dev/docker-compose.api.yml`; disabled
  by default in offline/local mode).
- Validate live `fs-tech.io` sessions server-to-server against `POST /api/v1/corp-demo/verify`
  with an 8-second TTL cache (keyed by SHA-256 of the session token, invalidated immediately on
  sign-out) and strict fail-closed behavior on `401`, `403`, `none`/unassigned role, suspension,
  or unreachable auth service:
  - `effectiveRole == "admin"` (`fs-tech.io` Full Admin or explicitly assigned Admin) maps to full
    CEO Desk authority (`principal_id = company.ceo`, `kind = "owner"`, `scopes = ["*"]`).
  - `effectiveRole == "read_only"` (`fs-tech.io` Read-Only Admin or assigned Read-Only) maps to
    `PAIRING_READ_ONLY_SCOPES` plus an HTTP middleware guard rejecting all non-`GET`/`HEAD`
    requests (`403`).
- Expose `GET /api/v1/auth/mode`, `POST /api/v1/auth/fstech-login` (sets `HttpOnly; SameSite=Lax`
  cookie `fstech_corp_session`, plus `Secure` on HTTPS), and `POST /api/v1/auth/fstech-logout`
  in `company/service.py`. Existing local owner tokens, API Manager, CLI, and paired companion
  devices remain 100% supported.
- Update CEO Desk (`DESK_HTML` + `assets/hq/world-engine.js` SSE) and Companion PWA
  (`companion/src/api/client.ts`, `companion/src/App.tsx`) to authenticate via `fs-tech.io`
  `HttpOnly` cookies (hiding the legacy owner-token paste box when `fstech_auth_enabled` is true
  and presenting a clean **"Sign in with FS-Tech.io"** login when accessing LAN/Tailscale directly,
  while auto-authenticating with zero login prompt when accessed via `https://fs-tech.io/corp-demo/desk`).
- Load `/etc/fs-corporation/env` and `/etc/fs-corporation/secrets.env` safely inside
  `deploy/fs-dev/docker-entrypoint.sh` from the read-only bind mount (keeping provider keys out of
  `docker inspect Config.Env` and allowing non-root Docker Compose rebuilds on `fs-dev`).

**Alternatives considered.** Issuing long-lived static JWTs or storing owner tokens in browser
`localStorage` (rejected — stale permissions on revocation and browser token exposure). Replacing
local owner-token auth completely (rejected — offline local starter mode and CLI/API Manager
automation must continue working without `fs-tech.io`).

**Consequences.** Verified with `tests/test_fstech_auth.py` (658/658 unit tests passing), Companion
PWA build, and live verification on `fs-dev` (`http://192.168.4.100/desk`,
`http://192.168.4.100/`, and `https://fs-tech.io/corp-demo/desk`). Zero Alembic migration required.

### ADR-082 — AI Recruiting Office, Per-Connection `$ USD` Spend Limits, Organized Tabbed CEO Desk & Interactive Full-Screen 3D HQ (v0.3.93)

**Context.** Operators requested five cohesive improvements to make FS-Corporation's CEO Desk and 3D
headquarters practical as a daily executive workspace:
1. An **AI Recruiting Office** (gated on an active AI agent API connection) that uses the best
   available active model to synthesize tailored job candidates with personality traits, skills,
   background, and validated 3D sprite appearance, allows full customization before hiring, and
   hires directly into any job opening.
2. **Simple dollar-based API usage limits (`$ USD`)** per AI agent API connection enforced fail-closed
   in integer minor currency units (`spend_limit_cents`) across CEO Desk, Companion PWA, and native
   API Manager.
3. Replacing long vertical CEO Desk scrolling pages with **clean, type-grouped workspace tabs and
   sub-tabs** (defaulting cleanly to the primary `HQ 3D Campus` view while preserving existing DOM
   section IDs and deep-link navigation).
4. A **resizable / full-screen real-time 3D HQ window** (`Compact` / `Standard` / `Theater` /
   `Full Screen` + drag-to-resize handle) with enhanced architectural 3D room furniture, articulated
   3D sprite models, click-to-zoom into rooms showing live confirmed meetings and work, and direct
   in-window **AI employee interaction** with live 3D speech bubbles above employee heads.

**Decision.**
- **Schema & Alembic `0031_recruiting_and_interactions`:** Add `recruiting_candidates` and
  `employee_interactions` tables cleanly via Alembic migration `0031` (`company/schema.py`,
  `company/migrate.py`).
- **Dollar Spend Limits (`spend_limit_cents`):** Parse USD limits via `Decimal` into exact integer
  cents (`0` = unlimited) in `company/core.py` (`upsert_model_profile`, `set_model_profile_spend_limit`,
  `POST /api/v1/model-profiles/{profile_id}/spend-limit`). Enforce fail-closed inside
  `Company.invoke_model()` (raising `PermissionError` → HTTP `403` once cumulative `billed_costs`
  reach `spend_limit_cents`), and surface utilization & `$ USD` controls in `token_usage_summary()`,
  CEO Desk (`assets/hq/settings-ui.js`), Companion PWA (`companion/src/AgentRoutingPanel.tsx`), and
  native API Manager (`company/api_manager_app.py`).
- **AI Recruiting Office (`company/recruiting.py`, `assets/hq/recruiting-ui.js`):**
  - `select_best_active_model()` fails closed when no active AI connection exists or all profiles are
    budget/spend-exhausted, ranking flagship live models first (`gemini-3` / `gemini-2.5-pro` /
    `claude-opus` / `gpt-5` > fast cloud > local keyless).
  - Endpoints: `GET /api/v1/recruiting/openings`, `GET /api/v1/recruiting/candidates`,
    `POST /api/v1/recruiting/generate-candidates`, `PATCH /api/v1/recruiting/candidates/{id}`,
    `POST /api/v1/recruiting/candidates/{id}/hire`, `POST /api/v1/recruiting/candidates/{id}/dismiss`.
  - Candidate sprites validate strictly against `config/sprite-sets.json` (`body`, `allowed_palettes`,
    `layers`); hiring atomically creates/assigns the position, persists profile/traits/skills/sprite,
    optionally appoints a vacant department head, and projects the new hire directly into 3D HQ.
- **Direct 3D Employee Interaction (`GET/POST /api/v1/employees/{id}/interactions|interact`):**
  - Routes through the employee's assigned (or best active) AI model using strictly confirmed room
    tasks, meetings, and employee personality/skills; logs real `billed_costs` and persists
    transcripts in `employee_interactions`; emits `employee.interaction` events; strictly advisory
    task data (cannot modify policy or bypass CEO approvals).
- **Enhanced Resizable / Full-Screen 3D Engine & Tabbed CEO Desk (`assets/hq/world-3d.js`,
  `assets/hq/world-engine.js`, `assets/hq/world.css`, `assets/hq/desk-features.js`,
  `assets/hq/desk-ui.css`, `company/service.py`):**
  - Upgraded 3D rooms (ergonomic chairs, dual monitors, blinking server LEDs, wall Kanban boards,
    holographic conference tables, lamps, plants, meeting pulse rings) and articulated 3D sprites
    (animated stride legs, body silhouettes, typing/gesturing arms, eyewear/headwear/badges,
    floating nameplates, live 3D speech bubbles).
  - Added `Compact` / `Standard` / `Theater` / `Full Screen` (Fullscreen API + CSS full-viewport) +
    drag resizer, in-window Room Zoom HUD (`#hq-3d-room-hud` with confirmed meetings, tasks, and
    clickable staff), in-window Employee Interaction HUD (`#hq-3d-worker-hud` with live chat + inline
    trait/skill editing), and live SSE Business Feed (`#hq-3d-live-feed`).
  - Reorganized CEO Desk into 6 clean grouped workspace tabs (`HQ 3D Campus` default, `Recruiting &
    People`, `Work & Operations`, `Finance & Budgets`, `Agent APIs & Limits`, `Governance & System`,
    plus optional `All`) with per-group sub-tab bars synced to the sidebar; fixed `[hidden]` CSS
    specificity so overlays/pills never intercept clicks when hidden; raised default
    `FS_CORP_RATE_LIMIT_AUTH` to `360`/min for multi-surface CEO sessions while keeping
    `unauthenticated_limit` at `60`/min.

**Alternatives considered.** Storing dollar caps as floating-point dollars in SQLite (rejected —
violates integer minor currency units invariant). Allowing recruiting generation to fabricate mock
candidates offline when disconnected (rejected — violates fail-closed API-gated requirement).
Removing `data-domain-tab="all"` or renaming legacy DOM section IDs (rejected — preserves deep links
and backward-compatible unit contracts).

**Consequences.** Version lockstepped at **0.3.93** with Alembic head `0031_recruiting_and_interactions`.
Verified across full Python unittest suite (`662/662`), Companion PWA build, `check_bundle.py`,
`company.consultant`, headless Chromium full-UX E2E (6/6 stages, `0` errors, `0px` overflow),
rebuilt macOS/Windows/Vault release bundles, live `fs-dev` Docker deployment, and updated
`fs-tech.io` live demo & Downloads Vault links.

### ADR-083 detail

**Context.** On live multi-provider hosts (such as `fs-dev` with Gemini + Anthropic + OpenAI keys),
`google-gemini-3-pro` (`gemini-3.1-pro-preview`) ranked first alphabetically at tier 100 in
`company/recruiting.py`. When that preview model returned HTTP 429 quota exhaustion, neither
`generate_candidates()` nor `interact_with_employee()` failed over to healthy sibling models, and
FastAPI had no `httpx.HTTPError` mapping in `run()`, leaking raw HTTP 500 Internal Server Errors.
Additionally, the CEO Desk rendered its text-based sitemap rail (`Home · Work · People · Money · More`)
at the top/left instead of a clean bottom footer, and mobile users needed full standalone web-app
ergonomics (PWA manifest, safe-area viewport, horizontal-scroll tabs, bottom-sheet 3D HUD, and
two-finger pinch-to-zoom).

**Decision.**
- **Multi-provider failover & stable-model priority (`company/recruiting.py`, `company/service.py`):**
  - Rank stable production flagship models (`claude-sonnet-4`, `claude-opus`, `gemini-2.5-pro`, `gpt-5`,
    `gpt-4.1`, `gpt-4o`, `gemini-2.5-flash`) strictly ahead of `-preview`/`-exp` tiers via
    `select_ranked_active_models()`.
  - Iterate through all ranked credential-ready, non-exhausted models in `generate_candidates()`
    (with `max_tokens >= 3072` and Gemini `response_mime_type: application/json`) and
    `interact_with_employee()`, failing over automatically on HTTP 429/5xx, network errors, invalid
    JSON, or per-profile spend caps while honoring optional user-selected `profile_id` (`#recruiting-model-select`).
  - Raise `ProviderGenerationError` and map it (plus raw `httpx.HTTPError`) in `service.py` `run()` to
    structured HTTP `429` or `502` JSON — never raw HTTP `500`.
- **Bottom Sitemap Footer (`company/service.py`, `assets/hq/desk-ui.css`):**
  - Move `#sidebar` (`Home · Work · People · Money · More` + `#desk-version`) from a top/left `<aside>`
    to `<footer class="rail sitemap-footer" id="sidebar">` after `</main>`, preserving every section ID,
    `rail-group-label`, and anchor link while giving the workspace full width.
- **Mobile Web App UX (`company/service.py`, `company/rate_limit.py`, `assets/hq/desk-ui.css`, `assets/hq/world.css`, `assets/hq/world-3d.js`):**
  - Serve `GET /desk-manifest.webmanifest` (exempt from rate limits) with `display: "standalone"` and
    add mobile web-app `<meta>` tags (`viewport-fit=cover`, `apple-mobile-web-app-capable`,
    `mobile-web-app-capable`) to `DESK_HTML` and `WELCOME_HTML`.
  - Add mobile bottom-sheet `.hq-3d-hud-panel`, touch-scrollable tab bars, compact 3-up KPI metrics,
    `100dvh` fullscreen stage, and multi-touch two-finger pinch-to-zoom + pan in `world-3d.js`.

**Alternatives considered.** Falling back to synthetic non-AI candidates on provider failure (rejected —
violates fail-closed AI-gated requirement and honesty invariant). Hiding the sitemap links completely
(rejected — preserves full five-domain sitemap IA cleanly at the bottom of the page).

**Consequences.** Version lockstepped at **0.3.94** (no Alembic revision required). AI Recruiting Office
succeeds transparently across multi-provider hosts even when preview quotas are exhausted, never emits
raw HTTP 500 on provider errors, and functions cleanly as both a desktop and mobile web app.

### ADR-084 detail

**Context.** On upgraded or pre-existing SQLite databases where `departments` rows existed prior to
`department_seats` seeding, `bootstrap_starter_workspace()` only checked `dept_count == 0`, leaving
`department_seats` empty so Quick Hire failed with HTTP 422 (`Seat missing; seed catalog first`).
Additionally, `list_openings()` checked `seat.status == "filled"` instead of `status in {"active", "filled"}`
and omitted dormant departments, and operators wanted a single **Quick Hire All Available Seats**
action to hire the best candidates for the minimum operating positions across all departments.

**Decision.**
- Add `Company.ensure_department_seat(department_id)` in `company/core.py`; call it inside
  `appoint_head()`, `vacate_head()`, `hire_candidate()`, and `bootstrap_starter_workspace()` (which
  now also re-runs `seed_catalog()` whenever `seat_count < dept_count` or `pos_count == 0`).
- Fix `list_openings()` in `company/recruiting.py` to include all non-retired departments, accurately
  detect filled head seats (`status in {"active", "filled"} and principal_id`), and expose
  `minimum_operating_openings` / `minimum_operating_vacant_count` / `operating_departments`.
- Add `POST /api/v1/recruiting/quick-hire-all` (`organization.write`, fail-closed on active AI API
  when seats need generation) backed by `quick_hire_all_operating_seats()`: scores existing draft
  applicants per vacant department head seat (`_score_candidate_for_department`) to pick the strongest
  match, AI-generates 1 elite Department Head per remaining vacant operating department in batches of 5
  with full multi-provider failover, activates dormant departments cleanly, and hires all winners into
  their HQ rooms.
- Add `#recruiting-quick-hire-all-btn` to the CEO Desk AI Recruiting Office with live remaining-seat
  counter and idempotent completion state (`All N Operating Seats Filled ✓`).

**Consequences.** Version lockstepped at **0.3.95** (no Alembic revision required). Quick Hire works
reliably on both fresh and upgraded databases, and a single click staffs all 14 core operating
department head seats with top-ranked existing applicants and AI-generated Department Heads.

### ADR-095 — AI Room & Department Architect Chat Agent, Ideal Employee Auto-Hire & First-Class Human Employees (v0.4.6)

**Context.** Building new rooms and departments manually required drafting operational context, rules, goals, and starter positions by hand and then running separate recruiting flows to staff the department. Owners also requested first-class representation of real human executives alongside AI workers (starting with Andrew — CEO, Jeff — Director of User Experience and Design, and Branden — CFO on the live company) with clean visual distinction and editable attributes.

**Decision.**
- Add `company/org_architect.py` exposing `architect_chat()` (`POST /api/v1/org/architect/chat`, `organization.write`) and `apply_architect_plan()` (`POST /api/v1/org/architect/apply`, `organization.write`, idempotent via `Idempotency-Key`). Chat fails closed when no active AI connection is configured or spend/token caps are exhausted, reuses multi-provider failover (`select_ranked_active_models()`), logs real `billed_costs`, emits `org.architect_chat`, and treats all model outputs strictly as editable proposals until confirmed via `apply`.
- Add `assets/hq/org-architect.js` (`window.FSOrgArchitect`) wired into **Office → Change rooms**, **People → Departments** (including live Context/Rules/Goals rendering on department pages and upgraded Add/Edit dialogs), and **People → Hire**: users converse with the Architect AI to fill department `context`, `rules`, `goals`, and starter jobs directly into the form, review/edit proposed ideal employees and target departments, and auto-hire selected staff into their appropriate departments, seats, and HQ rooms in one click.
- Add first-class `employee_type` (`"human" | "ai"`) and `is_human` fields normalized from `employees.attributes` JSON (zero schema change — Alembic stays at `0032`), exposed across `employee()`, `worker_card()`, `development_roster()`, `_room_with_org()`, `room_detail()`, `.md` blueprint import/export (`company/custom_worker.py`), Desk/3D HQ (`Human` pill + `★` nameplate), and Companion Phone, plus `Company.ensure_human_employee()` and `scripts/provision_human_leaders.py` for idempotent executive provisioning.

**Consequences.** Version lockstepped at **0.4.6** across `company/__init__.py`, `pyproject.toml`, and `companion/package.json` (Alembic stays at `0032`). Zero existing starter tests are disturbed because human leaders are provisioned explicitly via `ensure_human_employee()` / `scripts/provision_human_leaders.py` or Desk UI rather than hardcoded into generic `bootstrap_starter_workspace()`.

### ADR-094 — Custom Workers from Documented Markdown Blueprints (`.md`) + Sprite Images (v0.4.5)

**Context.** Owners and HR needed a deterministic, repeatable, version-controllable way to create fully developed custom workers from a Markdown specification (`.md`) paired with a custom character sprite image, covering every persisted employee attribute (identity, department, primary & secondary roles, department head appointment, seniority, career ladder level, headline, background, viewpoint, growth focus, personality traits, skills, strengths, responsibilities, operating guidelines, decision principles, tools, tags, model profile pin, voice casting hints, layered sprite fallback, initial performance goals, and custom attributes) without requiring live AI token spend or manual multi-step edits.

**Decision.**
- Document canonical blueprint format `format_version: 1` in `docs/27-custom-worker-format.md` and ship a starter template at `examples/custom-worker-template.md` plus `GET /api/v1/workers/blueprint/template`.
- Implement `company/custom_worker.py` with zero new third-party dependencies: a strict pure-Python YAML-frontmatter + Markdown section parser (failing closed on unknown frontmatter keys, unsupported versions, missing required attributes, unknown departments/models/career levels, or out-of-bounds voice/sprite specs) and a magic-byte binary image validator accepting PNG, WebP, and JPEG (16–2048 px, <= 2 MB) while rejecting SVG/HTML/XML to eliminate stored XSS.
- Add forward-only Alembic migration `0032_worker_sprite_images` creating `worker_sprite_images` BLOB storage inside SQLite so custom sprites commit transactionally with employee creation, survive `backup`/`restore`, stay decoupled from frequent roster/HQ JSON payloads (which carry lightweight `custom_image` metadata + `sha256` URL only), and stream with `ETag`, `X-Content-Type-Options: nosniff`, and `Content-Security-Policy: default-src 'none'`.
- Wrap `create_custom_worker()` in a single `with company.tx():` transaction enforcing `organization.write` (plus `model.assign` when `model_profile` is set) and emitting `worker.custom_blueprint_created`. Keep all blueprint prose strictly advisory employee persona metadata subordinated to root company policy and CEO approvals.
- Render custom sprite images cleanly across 2D SVG (`assets/hq/sprites.js`), 3D Isometric Campus as depth-sorted 2.5D standees (`assets/hq/world-3d.js`), Desk People/Hire/Sprite Studio (`assets/hq/app-pages.js`, `assets/hq/world-engine.js`), and Mobile Companion PWA (`companion/src/world/SpriteAvatar.tsx`, `companion/src/phone/Pages.tsx`) using authenticated `blob:` URL caches; wire `voice` attributes into `assets/hq/hq-audio.js`, rich persona attributes into 3D chat and Boardroom meetings, and add CLI `import-worker`, `export-worker`, and `worker-template` commands plus `GET /api/v1/workers/{id}/blueprint.md` round-trip export.

**Consequences.** Version lockstepped at **0.4.5** with Alembic head **`0032_worker_sprite_images`**. Owners can author, version-control, share, validate, import, and export rich custom workers with custom sprite art across Desktop, Web, Phone, API, and CLI with zero extra Python packages and full transactional/policy safety.

### ADR-093 — Plain-Language Graphite-and-Blue App Shell over CEO Desk & Companion PWA (v0.4.4)

**Context.** The CEO Desk and Companion PWA exposed every operational capability across internal headings and long tabbed panels, requiring an owner to know internal system structure to locate pending approvals, budgets, or staff records. A plain-language five-place redesign (originally drafted on v0.3.95 as proposed ADR-085) needed to be audited and forward-ported onto the v0.4.3 codebase without losing v0.3.96–v0.4.3 capabilities (Boardroom Brainstorming, Department Repositories, 5-Step Project Wizard, Office Metrics, Native Desktop zero-sign-in loopback auth, OTA Software Updates, and 3D Campus Audio & Multi-Voice Speech).

**Decision.**
- **Desk Shell (`assets/hq/app-shell.js`, `app-pages.js`, `app-money.js`, `app-shell.css`, `assets/hq/fonts/inter-latin.woff2`):** Draw five plain-language places (**Today**, **Office**, **Projects**, **People**, **Money**) plus **Settings** on top of `/desk` in graphite-and-blue with bundled Inter typography (and aligned 3D campus cosmic palette in `world-3d.js`). Preserve every existing `DESK_HTML` panel, ID, scope gate, and script intact in `.fs-attic`, borrowing panels on demand under **Settings → System → Advanced** and routing all legacy `#anchor` links (including `#ota-updates-panel`, `#repository-work`, `#office-metrics`).
- **v0.3.96–v0.4.3 Integration:** Keep `#meeting-panel` (Boardroom Brainstorming) and `#hq-audio-popover` (3D Campus Audio & Voices) visible when opened on the Office stage with toolbar controls for Boardroom, Sound Mute/Unmute, and Voices; handle `project_kickoff` Brainstorming decisions in Today (with editable practice budgets and `POST /api/v1/meetings/decisions/{id}/decide`); surface the Guided 5-Step Project Wizard, Repositories, `run-queued` execution, readable deliverables, and Event-Backed Office Metrics under Projects/Goals; surface Software Updates (OTA) in the top bar and Settings → System; and honor `desktop_mode` / `local-desktop` zero-sign-in sessions in Settings → System.
- **Companion Phone Shell (`companion/src/phone/*`, `companion/src/App.tsx`, `companion/src/api/client.ts`, `companion/src/styles.css`, `companion/src/world/HqWorldView.tsx`):** Present the matching five-place bottom bar (`Today · Office · Projects · People · Money`) plus Settings gear, kickoff decision review, 360px touch-safe wrapping, and `#/detail?tab=...` access to every detailed panel.
- **No API, database schema, or permission changes:** Every action calls existing fail-closed endpoints, stays disabled without the required scope, keeps real / set-aside / practice money separately labelled, and never invents operational state.

**Alternatives considered.** Extracting the v0.3.95 redesign archive directly (rejected — would discard eight releases from v0.3.96–v0.4.3). Rewriting legacy panels in place (rejected — higher regression risk across 700+ existing tests and deep links).

**Consequences.** Version lockstepped at **0.4.4** across `company/__init__.py`, `pyproject.toml`, and `companion/package.json` (Alembic remains at `0031`). Supersedes the visual styling of cosmic midnight / Syne / Manrope on Desk and Companion while retaining all underlying behavior and tests.

### ADR-092 — 3D Campus Audio Controls, Procedural Worker Action SFX & Real-Time Multi-Voice Employee Speech (v0.4.3)

**Context.** Operators observing the 3D Corporate Campus, running live Collaborative Brainstorming meetings, or chatting directly with employees inside the 3D window had no audio feedback for worker actions and had to read every employee's message silently instead of listening to conversations unfold in real time with distinct employee voices.

**Decision.**
- Create a zero-dependency client-side audio & speech module (`assets/hq/hq-audio.js`, `window.FSHqAudio`) using the browser's Web Audio API for warm, cooldown-throttled procedural sound effects (`footstep`, `seat_arrive`, `typing`, `meeting_chime`, `meeting_end`, `deliverable`, `qc_pass`, `hire_fanfare`, `chat_pop`, `alert_warn`, `ui_click`) triggered strictly by confirmed 3D worker actions and persisted SSE events (never inventing operational state).
- Implement deterministic, collision-avoiding, register-aware per-employee voice casting across local `window.speechSynthesis` voices (filtering novelty voices, assigning unique voices + natural pitch/rate offsets, and allowing per-employee overrides in `localStorage`) with a sequential playback queue, Markdown speech sanitizer, and stall-prevention watchdog.
- Add `#hq-audio-toggle` (Mute/Unmute) and `#hq-audio-popover` (SFX toggle, Voices toggle, volume slider, Skip/Stop, and Employee Voice Cast with per-employee voice selectors & Test buttons) directly inside `#hq-stage`, animate a pulsing 3D speaking halo over the active speaker (`world3d.setActiveSpeaker`), pace real-time Boardroom turns smoothly via `waitUntilIdle()` when unmuted, add **🔊** replay buttons on Boardroom turns & Direct 3D Employee Chat replies, and trigger `refresh()` on `hq-meeting` SSE events so live conversations play even when the Boardroom panel is hidden.

**Consequences.** Version lockstepped at **0.4.3** (Alembic stays at `0031`). Works 100% offline with zero external audio assets or third-party TTS API keys/spend, respects browser autoplay policies cleanly, and strictly silences all sound effects and speech immediately when muted.

### ADR-091 — Fail-Closed SHA-256 Over-The-Air (OTA) Software Updates (v0.4.2)

**Context.** Desktop operators running installed macOS (`.app`/`.dmg`/`.pkg`) and Windows (`Setup.exe`/`Portable`) builds had no in-app mechanism to discover newer FS-Corporation releases published to `https://fs-tech.io/api/v1/updates/fs-corporation/latest.json`, authenticate to the protected FS-Tech Downloads Vault without exposing credentials to the browser, verify cryptographic SHA-256 checksums, back up `company.db` before upgrading, or launch the platform installer cleanly. Meanwhile, hosted Docker deployments (`fs-dev`) must never self-mutate container binaries at runtime.

**Decision.**
- Add `company/ota.py` implementing SemVer 2.0 comparison, strict HTTPS + same-origin URL and no-redirect download enforcement (loopback HTTP permitted only in local tests), automatic host OS artifact selection, FS-Tech Vault browser device-code pairing + optional direct login stored strictly in `0600` `<data_dir>/ota/ota-auth.json` (never leaked to browser state, SQLite, or logs), streaming SHA-256 + byte-size + `X-Checksum-SHA256` verification, Zip-Slip extraction checks, TOCTOU SHA-256 re-verification right before install, deadlock-safe pre-update SQLite backups (`_create_pre_update_backup()`), and hash-chained `ota.checked` / `ota.downloaded` / `ota.applied` / `ota.failed` audit events.
- Expose 8 control-plane routes (`/api/v1/ota/*`) gated on `company.read` (status/check) and `company.pause` + `Idempotency-Key` (auth/download/apply), strictly failing closed (`403`) on auth, download, and apply when `desktop_mode=False` (hosted deployments stay read-only check-only).
- Add CEO Desk top-bar `#ceo-ota-pill` + Governance & System → **Software Updates (OTA)** panel (`assets/hq/ota-ui.js`), hash deep-link routing (`/desk#ota-updates-panel`), background launcher update check (`company/desktop_launcher.py`), and `fs-corporation update [status|check|download|apply]` CLI subcommands.

**Consequences.** Version lockstepped at **0.4.2** (Alembic stays at `0031`). Native desktop installations automatically detect newer releases, verify exact SHA-256 integrity before touching the system, preserve user data with an automatic SQLite backup, and launch the native OS upgrader, while hosted servers stay strictly immutable.

### ADR-090 — Multi-Wave Project Wizard Execution, Live Brainstorming Attendee Editing & Universal Desktop/Hosted Local + GitHub Repo Attachment (v0.4.1)

**Context.** Real-world testing after `v0.4.0` uncovered three operator friction points: (1) dependent Wave 2+ tasks in the Project Wizard stayed `queued` while `project_detail()` did not surface readable deliverable contents or attached repos; (2) stale open Boardroom meetings hid `#meeting-form` entirely, `Clear` snapped back to 3 forced defaults, and attendees could not be edited once a brainstorming meeting started; and (3) on hosted web deployments (`desktop_mode=False`, e.g. `https://fs-tech.io/corp-demo/desk`), users could not attach local folders via the browser, inspect public GitHub URLs without a token, or connect a `GITHUB_TOKEN` inline when host secret mounts were read-only, while Work → Repositories buried its Browse button inside a collapsed `<details>` element. Additionally, rapid multi-feature Desk sessions could exhaust the `360/min` authenticated rate limit.

**Decision.**
- Upgrade `company/project_wizard.py` to resolve topological dependency waves (passing completed upstream deliverables to downstream leads), add `POST /api/v1/projects/{id}/run-queued`, emit `repository.assign` via `repo_work.command("assign")`, enrich `company/core.py:project_detail()` with safe `deliverable_text` (`artifacts.storage_uri` matched by `hash` or `task_id`) and `repository_assignments`, and auto-open the Project Deliverables Drawer from the wizard completion card.
- Fix `assets/hq/boardroom.js` attendee selection (`userCustomizedAttendees` prevents `Clear` snap-back, normalized `emp.id || emp.employee_id`, search filter), add `+ End & New Brainstorming` (`close_existing: true`) to close stale meetings in 1 click, and add live mid-meeting `POST /api/v1/meetings/update_participants` (`meeting.participants_updated` event projected onto 3D HQ `activity_sessions`).
- Add `POST /api/v1/local-drive/upload-folder` (`webkitdirectory` browser folder upload filtered through `repo_gateway.allowed()`, stored under `<data_dir>/uploaded-projects/<slug>`) so hosted users can attach local folders without weakening the `403` fail-closed boundary on server-side `/api/v1/local-drive/browse`; allow zero-token public GitHub URL inspection & snapshot (`allow_https=True` for `source="github_pat"`); add inline `POST/DELETE /api/v1/github-pat/connect` with writable `<data_dir>/secrets.env` (`0600`) fallback in `company/local_secrets.py`; expose an always-visible `#rw-browse-top-btn` in Work → Repositories with initialized brief/criteria/department defaults; and raise default `FS_CORP_RATE_LIMIT_AUTH` to `1200/min` (unauthenticated limit stays `60/min`).

**Consequences.** Version lockstepped at **0.4.1** (Alembic stays at `0031`). Both native desktop installs and hosted `fs-tech.io/corp-demo/desk` can run multi-wave Project Wizard work to completion, inspect readable deliverables immediately, assign/edit brainstorming attendees at any point, and attach local folders or public/private GitHub repos without ever exposing server filesystems or tokens.

### ADR-089 — Worker-Executing Project Wizard, Local Drive & GitHub PAT Repo Browser, Collaborative Brainstorming & Editable Kickoff Decisions (v0.4.0)

**Context.** Operators completing the 5-Step Project Wizard saw launch succeed with zero assigned or active worker execution because dispatches stalled in `blocked_vacant_head` / `queued_for_head`, newly staffed leads lacked project-scoped task grants and completed onboarding training, and `repo_work.assign` received mismatched parameter names. Furthermore, attaching projects previously depended on configuring a full GitHub App or manually placing Git repos in `local repos/`, offering no local drive browsing, no simple read access to private GitHub repositories, and no way to hold a free-form collaborative brainstorming meeting with any employees before enrolling a project or to review/edit projected budgets and start dependencies in a meeting sidebar or CEO Pending Decisions inbox.

**Decision.**
- Upgrade `company/project_wizard.py` to fulfill every owner-approved start dependency atomically: wire active API Manager models, auto-staff vacant department head seats, complete & certify due onboarding via the official auditable `study_skill` + `certify_skill` HR pipeline (never bypassing `_require_employee_training`), amend non-wildcard project grants for owner and implementing leads, transition dispatches to `assigned` via `assign_dispatch()`, queue all tasks, immediately execute ready root tasks via active AI models (with deterministic offline fallback), persist SHA-256 deliverables, and run independent QC (`_is_qc()` extended to recognize active hired/seated Quality Control employees while preserving strict producer != inspector separation).
- Add `company/local_drive.py` and `/api/v1/local-drive/{status,browse,inspect,native-pick,register}` strictly gated on `desktop_mode=True` (or explicit `FS_CORP_ALLOW_LOCAL_DRIVE_BROWSE=1`) so hosted/remote deployments (`fs-dev`, `fs-tech.io`) fail closed (`403`). Extend `repo_gateway.py` & `repository_work.py` with `source="local_path"` (snapshotting both Git repos and non-Git folders read-only into isolated bare review repos without modifying user folders).
- Add `company/github_pat.py`, `/api/v1/github-pat/{status,repos,inspect,pull}`, and `GITHUB_TOKEN` support in `local_secrets.py` + `api_manager_app.py`, allowing private & public repo listing, manifest dependency parsing (strictly untrusted task data), read-only `source="github_pat"` assignments, and credential-free ephemeral `GIT_CONFIG_COUNT=1` pulls without requiring a GitHub App.
- Upgrade `company/meetings.py`, `company/core.py:decisions_inbox()`, `assets/hq/boardroom.js`, `assets/hq/repo-browser.js`, and `assets/hq/desk-features.js` to support project-optional collaborative brainstorming with 1–6 employees, live CEO interjections (`ceo_message`), AI/fallback plan synthesis (`synthesize`), a right-hand editable **Meeting Summary & Dependencies Sidebar** with 1-click **✓ Approve & Start Project** (`approve_plan`), and queued `project_kickoff` items in CEO Pending Decisions (`queue_decisions` + `/api/v1/meetings/decisions/{id}/decide`) with inline editable `$ USD` budgets.

**Consequences.** Version lockstepped at **0.4.0** (schema stays at Alembic `0031`; new meeting/local-project state persists cleanly in the append-only event log). Completing the Project Wizard or approving a brainstorming meeting immediately staffs, assigns, and runs worker deliverables with full audit provenance; native desktop owners can browse local drives and read private GitHub repos effortlessly while hosted servers remain strictly isolated.

### ADR-088 — Native Local Desktop Zero-Sign-In Loopback Session & Immediate API Manager Key Detection (v0.3.99)

**Context.** Installed macOS and Windows desktop builds start a loopback-only FastAPI server (`company/desktop_launcher.py`) without `FS_CORP_FSTECH_AUTH_URL`. Previously, opening `http://127.0.0.1:8000/desk` landed with no `localStorage.ownerToken` and `#fstech-auth-overlay` hidden, while `#owner-token-row` sat inside the Governance tab — causing the CEO Desk to display `"API Keys: sign in"` / `"Sign in to check API Manager"` even after the user added an API key in the native API Manager app. `fs-tech.io` SSO is exclusively for the hosted live demo and should never be required on the native installed desktop app.

**Decision.**
- Add opt-in `desktop_mode: bool = False` to `create_app()`, enabled solely by `ManagedServer.start()` in `company/desktop_launcher.py` when bound strictly to loopback (`127.0.0.1`, `localhost`, `::1`) and `not fstech_client.enabled`.
- Issue an `HttpOnly; SameSite=Strict` HMAC-SHA256 desktop session cookie (`fscorp_desktop_session`) bound to a per-process 256-bit secret and the current owner's `token_hash` in SQLite `identities` on `GET /` and `GET /desk` HTML navigations only (never on `/api/v1/*`, never behind proxy headers `X-Forwarded-*`/`CF-Connecting-IP`, and never embedding `owner.token`).
- Enforce fail-closed `Sec-Fetch-Site` and loopback `Origin` CSRF validation on all cookie-authenticated mutations (`403`), preserve `401` on raw unauthenticated `/api/v1/*` requests, and invalidate existing desktop cookies immediately on `owner.token` rotation.
- Display a clean `Local Desktop · Owner` pill in the CEO Desk Command Bar (hiding `#owner-token-row` and `#fstech-auth-overlay`, clearing any stale `localStorage.ownerToken`), expand `ApiManagerBackend` auto-discovery across loopback ports `8000..8005`, and ping `/api/v1/company/api-connection` on local key save/delete so changes appear immediately.

**Consequences.** Version lockstepped at **0.3.99** (schema stays at Alembic `0031`). Installed macOS and Windows users open the desktop app and immediately use API Manager keys with zero sign-in friction, while hosted `fs-dev` and `fs-tech.io` Live Demo retain strict `fs-tech.io` RBAC/SSO boundaries.

### ADR-087 — Gemini Retired-Model Auto-Recovery, Guided Project Wizard, Seated 4×4 Hallway Campus, Hidden Edit Sidebar, Event-Backed Office Metrics & Custom Departments (v0.3.98)

**Context.** Google Gemini retired `models/gemini-2.5-pro` for new users (HTTP 404 suggesting `models/gemini-3.8-flash`), causing Boardroom continuation turns to fail when `google-gemini` remained pinned to `gemini-2.5-pro`. Meanwhile, setting up projects required hopping across five separate accordions, text fields lacked inline hover guidance/examples, the 4×4 hallway layout was presentation-only (snapping back to 8×6 in Architect mode), 3D workers stood upright instead of sitting at desks/conference chairs, HQ edit controls cluttered the live canvas, operators lacked event-backed Harmony/Efficiency metrics across Office/Department/Individual scopes, and custom departments could not store rich charter context, rules, goals, or chain of command.

**Decision.**
- Centralize Gemini 404 replacement-hint parsing and live `/v1beta/models` discovery (filtering non-text TTS/image/transcribe variants) with a 15-minute TTL cache in `company/model_provider.py:_complete_gemini()`; upgrade Boardroom turns in `company/meetings.py` to fail over across ordered policy-authorized profiles; add `POST /api/v1/model-profiles/repair-retired`.
- Persist the 4×4 hallway layout (`grid_cols=4, grid_rows=4`, central 2×1 Conference room at `(1, 1)`) in `default_floorplan_for()` and safely auto-upgrade unmodified legacy 8×6 starter plans in `upgrade_legacy_default_floorplan()` while preserving room IDs and custom plans.
- Return exact furniture chair anchors from `addRoomFurniture()` in `assets/hq/world-3d.js`, align `FSCampus.route()` to the 6-seat conference table ring, and render articulated seated 3D postures at desks and around the conference table.
- Relocate HQ floorplan/view/layer/camera/lighting/architect controls into a hidden-by-default collapsible `#hq-edit-sidebar` preserving all DOM IDs and scope checks.
- Add `company/project_wizard.py` (`POST /api/v1/projects/wizard/preflight` + idempotent `launch`) and `assets/hq/project-wizard.js` (5-step wizard with acyclic task DAG checks, integer-cent budget caps, and fail-closed dependency gates).
- Add `assets/hq/field-help.js` providing accessible hover/focus/tap `?` info popovers with descriptions and clickable examples across 45+ text fields.
- Add `company/metrics.py` (`GET /api/v1/metrics/office`) and `assets/hq/metrics-ui.js` deriving Harmony, Efficiency, Quality, Readiness, and Health Index strictly from confirmed persisted events/records with honest `Baseline` states and provenance counts.
- Extend `create_department()` / `update_department()` with validated `context`, `rules`, `goals`, `chain_of_command` (acyclic DAG check), `accent_color`, `starter_positions`, and `auto_place_room` stored in `departments.body` + `department_revisions` (no Alembic change; root policy always overrides custom department charter notes).

**Consequences.** Version lockstepped at **0.3.98** (schema stays at Alembic `0031`). Boardroom discussions, Project setup, 3D HQ presentation, Office Metrics, and Custom Departments operate cohesively with zero invented operational state.

### ADR-086 detail

An upstream branch would expose drafts before approval. Separate bare repositories support GitHub and local sources. Each candidate has one parent at the original main commit so intermediate revisions stay private. Assignment events reference Git objects by SHA. Idempotent commands and target reconciliation recover interrupted deliveries. The legacy merge path is disabled. Back up the separate Git volume with the database.

### ADR-085 detail

The Desk previously exposed activity markers, direct CEO chat and manually entered IDs. A CEO can now convene one project discussion at a time. Each command commits a turn through the existing idempotency and billing paths. The event log supplies both activity and transcript history. SSE carries event metadata and triggers an authenticated refresh. A bounded sequence in the initiating tab avoids an always-on worker and prevents observers from spending. Closing that tab may require a manual resume.

Generated IDs live inside command execution so retries recover the same queued work. Project grants determine the available actions. The floorplan renderer lays out the original starter rooms around a widened executive table, retaining their IDs and saved positions. This avoids migrating custom plans. No Alembic change.

### ADR-096 — Job Lock Correction & Prompt Fulfillment, Hideable 3D Right-Now List, Fill All Open Positions, and Investment Paper-Trading / Broker Lab (v0.4.7, Alembic `0033`)

**Context.** Operators trying to get real work done hit fragmented locked/blocked states across projects (missing policy grants, dormant departments, vacant heads whose `blocked_vacant_head` dispatches stayed stuck even after appointing a head, overdue onboarding training on new hires, hardware skill gaps where the UI checked `'certified'` instead of `'acquired'` and CEO study/QC clicks returned `403`, and unassigned dispatches with no inline actions). In addition, the `"Right now"` overlay on the 3D floor plan could not be hidden, `quick-hire-all` only staffed department heads leaving specialist roles vacant, and the `investment-research` pack had no portfolio simulation, charting, real-time quote trending, market learning journal, or graduated real-money broker/wallet workflow.

**Decision.**
- Add `company/job_unlock.py` (`inspect_project_locks`, `list_all_locked_items`, `fix_project_lock`, `fulfill_job_prompt`, `run_independent_qc_inspection`, `complete_and_certify_learning`) and update `Company.appoint_head()` to transition `blocked_vacant_head` dispatches back to `queued_for_head`. All unlocks run strictly through governed, audited APIs (versioned non-wildcard policy grants, documented study under `learner` + independent certification by `reviewer != learner`, independent seated Quality Control principal `!= producer != CEO`, and explicit owner confirmation before resuming a paused company).
- Add dedicated **Locked items** pages (`projects/locks` and `projects/<id>/locks`) with inline editable per-lock correction forms, a top **Job Text Prompt** that fulfills every resolvable locked item on new or existing jobs, and 1-click inline unlock/training buttons on Project and Person pages.
- Make the 3D floor plan's `"Right now"` list hideable (`fs_office_now_hidden` persisted in `localStorage`, inline `Hide` button, bottom-left toggle pill with live count, and View menu toggle; matching hide toggle on Phone Office).
- Add `fill_all_open_positions()` (`POST /api/v1/recruiting/fill-all-open-positions`) in `company/recruiting.py` to fill every open department head and team/specialist seat (company-wide or per-department) with optional AI generation, curated deterministic starter fallback, and automatic onboarding certification.
- Add forward-only Alembic migration `0033_investments` and `company/investments.py` + `assets/hq/app-investments.js` (Money → Investments): 1-click activation/staffing/room placement for Investment Research, Portfolio Strategy, and Investment Risk; strictly separated pretend-money (`mode='paper'`) vs. real-money (`mode='live'`) portfolios using integer cents & micro-units (`1e-6`); pure-SVG value trend graphs, asset allocation donut, holding performance bars, and ticker sparklines; live HTTPS Yahoo Finance / CoinGecko quote fetching (honest fail-closed errors offline + explicit manual/replay quotes); market learning & refinement journal; objective Proof-of-Concept graduation gates; and fail-closed vault-backed connector configuration for E*TRADE, Alpaca, Charles Schwab, Coinbase, Kraken, EVM wallets, and Solana wallets (`FS_CORP_LIVE_TRADING_ENABLED=true` host gate + per-order owner approval required for live execution).

**Consequences.** Alembic head advances to `0033_investments`. Everyday project execution and full-company staffing take one click or one text prompt without weakening any R01–R22 governance boundary, while investment departments can propose, graph, trend, and refine pretend-money portfolios before ever graduating to owner-approved live brokerage or crypto wallet execution.

For each future decision, add context, alternatives, rationale, consequences and superseded decision if any. Never rewrite history to suggest an untested choice was validated.
