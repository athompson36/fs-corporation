# Implementation roadmap and backlog

A milestone is complete only when its acceptance conditions are met and the handoff reflects actual behavior. Continue locally through unblocked tasks; obtain missing live configuration only when needed. This file is the authoritative nested backlog. Do not invent a parallel product.

## 0.4.7 · Job Lock Resolution & Prompt Fulfillment, Hideable 3D Right-Now List, One-Click Fill All Open Positions & Investment Paper-Trading / Broker Lab (ADR-096)

- [x] Add job locked-item inspection, inline per-lock correction, and plain-text prompt fulfillment (`company/job_unlock.py`, `/api/v1/projects/locks`, `/api/v1/projects/{id}/locks`, `/api/v1/projects/{id}/locks/fix`, `/api/v1/projects/fulfill-prompt`, `/api/v1/projects/{id}/fulfill-prompt`, `/api/v1/tasks/{id}/request-qc`, `/api/v1/learning/{id}/complete-and-certify`, `/api/v1/employees/{id}/certify-training`) preserving versioned policy grants, study+independent certification (`reviewer != learner`), independent QC (`inspector != producer != CEO`), and owner pause control; fix `appoint_head()` so seating a head immediately unblocks `blocked_vacant_head` dispatches.
- [x] Make the 3D floor plan's `"Right now"` overlay list hideable/collapsible with persisted preference (`localStorage`), inline Hide button, bottom-left Show/Hide pill with active count, and View menu toggle on Desk (`assets/hq/app-pages.js`) and Phone (`companion/src/phone/Pages.tsx`).
- [x] Add one-click `POST /api/v1/recruiting/fill-all-open-positions` (`fill_all_open_positions()` in `company/recruiting.py`) filling every vacant department head AND team/specialist role (globally or per-department) with optional AI generation, curated deterministic starter fallback, and automatic onboarding certification so new hires are immediately unlocked for work; surfaced across Desk People/Departments/Hire/Advanced Recruiting and Phone Companion.
- [x] Add Investment Departments & Paper-Trading Lab (`company/investments.py`, Alembic `0033_investments`, `assets/hq/app-investments.js`, Money → Investments): 1-click activation/staffing/room placement for Investment Research, Portfolio Strategy, and Investment Risk; pretend-money (`mode='paper'`) portfolio proposals with integer-cent and micro-unit accounting; pure-SVG portfolio value trend graphs, asset allocation donut chart, holding performance bars, and ticker sparklines; real-time HTTPS market quotes (Yahoo Finance & CoinGecko with honest fail-closed errors, plus manual/replay quotes); market learning & refinement journal; and Proof-of-Concept graduation gates + fail-closed vault-backed connectors for E*TRADE, Alpaca, Charles Schwab, Coinbase, Kraken, EVM wallets, and Solana wallets.
- [ ] Complete live broker OAuth / hardware-wallet signing flows on an owner-configured host (`FS_CORP_LIVE_TRADING_ENABLED=true`) only after Proof-of-Concept paper-trading validation passes.

## 0.4.0 · Worker-executing Project Wizard, Local Drive & GitHub PAT Repo Browser, Collaborative Brainstorming & Editable Kickoff Sidebar

- [x] Fulfill all project start dependencies in `company/project_wizard.py` (auto-wire active API Manager models, auto-staff vacant department heads, certify due onboarding via official auditable study + HR certification, amend scoped non-wildcard grants, attach local/GitHub PAT repo context, transition dispatches to `assigned`, queue tasks, execute ready worker deliverables with SHA-256 hashes, and run independent QC inspection; ADR-089).
- [x] Add desktop-only Local Drive Project Browser (`company/local_drive.py`, `/api/v1/local-drive/*`) supporting Git and non-Git folders, native OS folder picker, dependency manifest inspection, and strict fail-closed denial on hosted/remote servers.
- [x] Add GitHub PAT private & public repository reader (`company/github_pat.py`, `/api/v1/github-pat/*`, `GITHUB_TOKEN` in API Manager) supporting read access to private repos, manifest dependency parsing, and credential-free ephemeral pull/clone without requiring a GitHub App.
- [x] Upgrade Boardroom into a project-optional Collaborative Brainstorming Room (`company/meetings.py`, `assets/hq/boardroom.js`) supporting 1–6 employees from any department, live CEO mid-meeting messages, right-hand editable Meeting Summary & Start Dependencies Sidebar (`$ USD` budgets + 1-click Approve & Start Project), and CEO Pending Decisions Inbox (`project_kickoff` items with inline budget editing and 1-click approval).

## 0.3.99 · Zero-sign-in native desktop loopback session & immediate API Manager detection

- [x] Issue an `HttpOnly; SameSite=Strict` HMAC-signed loopback desktop session cookie (`fscorp_desktop_session`, bound to current owner identity hash, never exposing `owner.token`) on `GET /` & `GET /desk` strictly when `desktop_mode=True` on direct loopback without proxy headers or `fs-tech.io` SSO (ADR-088).
- [x] Enforce strict `Sec-Fetch-Site` / loopback `Origin` CSRF guards on cookie-authenticated mutations, keep raw unauthenticated `/api/v1/*` requests failing closed with `401`, and immediately invalidate sessions on `owner.token` rotation.
- [x] Enable `desktop_mode=True` in `ManagedServer` (`company/desktop_launcher.py`), scan loopback ports `8000..8005` + live hot-reload ping in `ApiManagerBackend`, and refresh Desk Settings/Recruiting immediately when API Manager keys change.

## 0.3.98 · Gemini 404 recovery, guided Project Wizard, 4×4 seated campus, edit sidebar, office metrics & custom departments

- [x] Auto-recover retired Gemini model IDs (`404` replacement hint + live `/v1beta/models` filtering), multi-provider Boardroom failover, and one-click `POST /api/v1/model-profiles/repair-retired` profile repair (ADR-087).
- [x] Guided 5-Step Project & Proposal Wizard (`POST /api/v1/projects/wizard/{preflight,launch}`) covering project basics, repository link, policy/capability/budget dependency preflight, team budgets, acyclic task DAG, and atomic launch.
- [x] Universal `?` field hover/focus/tap info popups with descriptions and clickable fill-in examples across Desk text inputs and textareas.
- [x] Persisted 4×4 hallway floorplan as default (preserving custom plans and auto-upgrading unmodified legacy 8×6 starter plans), articulated seated 3D workers at office desks and around the 6-seat Conference table, and hidden-by-default `#hq-edit-sidebar`.
- [x] Event-backed Office Metrics (`GET /api/v1/metrics/office` — Overall, Per-Department, and Individual `Harmony`, `Efficiency`, `Quality`, `Readiness`, `Health Index` with honest `Baseline` empty states and top Command Bar pills).
- [x] Custom Departments Builder (`context`, `rules`, `goals`, acyclic `chain_of_command`, accent color, starter positions, auto-placed 3D room, live Org Tree preview, and edit-in-place).

## 0.3.97 · Department repositories

- [x] Dispatch a GitHub App repository or local checkout to a staffed department with a private snapshot per proposal or completion.
- [x] Test independent inspection, exact owner approval, stale and dirty checkout denial, retries and PR delivery with disposable Git repositories.
- [ ] Validate protected branch checks on an owner-designated GitHub test repository.

## 0.3.96 · Guided operations and boardroom

- [x] Select project, assignment, request, acceptance and budget options. Generate stable task IDs for retried commands and show pending work.
- [x] Observe bounded project discussions across authenticated sessions and recover transcripts after reload.
- [x] Project attendees walking to the boardroom, retain custom geometry and support reduced motion. Extend both sprite renderers and the Companion.
- [ ] Next, exercise installed Windows x64 builds on a clean Windows host, including the read-only observer path and signed release evidence.

**v0.3.92 status:** Interactive Corporate HQ World, Layered Sprites, Audit Closure & Owner Follow-Ups (modular `/static/hq/*` Isometric Campus + 2D Tactical Blueprint + List + Floorplan Architect + Sprite Studio + SSE live stream on CEO Desk; matching Interactive HQ World & Sprite Studio in Companion PWA; 6 validated sprite sets at `GET /api/v1/sprite-sets`; enriched persisted department `room_detail` for floorplan rooms; root-owner wildcard `*` Desk session gate fix + floorplan/local-enroll fail-closed gates; `pyproject.toml` lockstep; `refund` finance adjustments; atomic `POST /api/v1/finance/provider-invoices/import-csv`; allowlisted `POST /api/v1/learning/{id}/study-url`; cooldown-gated `POST /api/v1/consultant/reviews/run`; ADR-074 & ADR-075; no Alembic; full HTTP + live Chromium browser E2E verified). Joins **v0.3.91 status:** ChatDev worker native build deps (opt-in image installs
`build-essential` + cairo headers for `uv sync`/pycairo; purge toolchain after; keep
`libcairo2`; ADR-073; fs-dev deploy sets `FS_CORP_WORKER_CHATDEV=1`). Joins
**v0.3.90 status:** ChatDev-in-worker depth (opt-in Dockerfile `uv sync` at pin;
`org.fs_corporation.chatdev_deps` label; `deps_ready` on status; gateway billed contract
test; optional fail-closed smoke; ADR-072; no Alembic; no control-plane ChatDev install).
Joins **v0.3.89 status:** Work-order measurement hardening (co-commit baseline/after with
replay writes; `json_extract` list filter; denied-scope GET test; ADR-071; no Alembic;
no UI/auth change). Joins **v0.3.88 status:** Provider invoice allocations (provider
invoice headers + allocations onto immutable `billed_costs`; informational variance on
summary/list/detail; desk `#budget` + companion Finance Browse/Manage provider group;
ADR-070; Alembic **0030_provider_invoices**; no Stripe, no auto-adjustments, no billed
mutate). Joins
**v0.3.87 status:** Consultant work-order measured before/after (baseline/after ops
snapshots on authorize/complete; `GET …/measurements` list + detail with arithmetic
deltas; desk `#consultant` + companion Home Needs-you; ADR-069; Alembic
**0029_work_order_measurements**; no invented scores). Joins **v0.3.86 status:** Finance open-next budget period (`POST …/open-next` after close; pricing honesty on finance summary; desk + companion Open next + hint; ADR-068; no Alembic; no auto-rollover on close). Joins **v0.3.85 status:** Desk remaining session gates fail-close division Activate, promotion decisions, staffing scan/decisions via extended `organization.write` gate; dispatch submit/recommend via `project.enroll` and `setDispatchEnrollEnabled`; README/VERIFICATION honesty; no new APIs. Joins **v0.3.84 status:** Desk corporate write forms session gate extends `organization.write` fail-closed to `#scorecard`, `#cross-department`, and `#corporate-upgrades` (three static submits + dynamic Close/Accept); per-section `data-org-write-notice`; extended `setOrgMutateEnabled` + `orgWriteEnabled`; 403 backup on Close/Accept; promotions/staffing ungated; no new APIs. Joins **v0.3.83 status:** Desk Organization session mutate gate fail-closes Organization Manage in `#departments` via shared `/api/v1/session` (`organization.write` scope); seven submit chips ship disabled with visible `#org-scope-notice`; init `setOrgMutateEnabled(false)`; Finance session/`company.pause` unchanged; 403 backup in `submitOrgCommand`; no new APIs. Joins **v0.3.82 status:** Desk Finance init-time mutate disable ships Finance mutate controls `disabled` with visible `#finance-scope-notice`; calls `setFinanceMutateEnabled(false)` at init; session/403 paths unchanged; no new APIs. Joins **v0.3.81 status:** Companion tab/mode URL flash fix batches sibling resets in `selectTab` / `handlePanelModeChange` via `stateAfterTabChange` / `stateAfterModeChange`; removes lagging reset effects; extends tsx `urlState` harness for transition sequences; no Router or new APIs. Joins **v0.3.80 status:** Desk Finance polish gates Finance mutations via `/api/v1/session` (`company.pause` scope); restores HQ openRoom simulated + reserved spend; scopes dump ban to `#budget` only; no new APIs. Joins **v0.3.79 status:** Companion finance URL polish drops dead Close-period Manage focus; cold-load/popstate use mode-aware `defaultGroupFor`; tsx `urlState` behavioral harness; no new APIs. Joins **v0.3.78 status:** Desk Finance surface expands `#budget` into Finance label + summary/lists/forms/close; section id unchanged; desk-native long scroll; no ModeSwitch or new APIs. Joins **v0.3.77 status:** Finance Browse/Manage (ModeSwitch + ManageClusters lists-vs-forms; finance in MODE_CAPABLE_TABS; `group` in browse+manage; close-period stays Browse in-row; no new APIs) joins **v0.3.76 status:** Mode/cluster/group companion URL sync (`mode`/`cluster`/`group` query params with App-owned state, replaceState, omit defaults, controlled panels; pairing hash unchanged) joins v0.3.75 empty-list unknown-project URL clear (`projectsLoaded` gates silent unknown-`?project=` clear after successful projects refresh), v0.3.74 Manage visual groups on Organization, Corporate, Projects and Workers via shared `useWideViewport` + `ManageClusters`, v0.3.73 Companion URL sync for `?tab=` and `?project=` with replaceState, v0.3.72 Projects list-row `span.muted` and Clear-on-loading, v0.3.71 Corporate Browse clusters with narrow-viewport segmented tabs and light Manage section-head titles, the prior v0.3.70 Org Browse/Manage polish, v0.3.69 Corporate/Workers section-head consistency, v0.3.68 Projects Browse split, cosmic-glass desk and companion, isometric HQ, SLO catalog, Web Push, feed poll, GitHub effect, container file gateway, same-host worker plane on `.101`, and fs-dev deployment. Live adapters are **opt-in and fail-closed**: they raise `NotImplementedError` until the owner supplies credentials, and on the fs-dev host GitHub webhooks, the market feed, and model invocation have run live. Live ChatDev execution and billed model calls from inside worker containers remain opt-in and fail-closed unless configured. Prior deployed fs-dev health was **0.3.91** (ChatDev worker native build deps).

All fourteen owner requirements in [00-project-context.md](00-project-context.md) and R01–R21 in [01-product-requirements.md](01-product-requirements.md) stay in force. Live GitHub, model, billing, market, and documentation-fetch credentials are owner-supplied per environment; a clone without them still runs every local check.

**Cross-cutting rules for every item**

- Run `python3 -m unittest discover -s tests -v` and `python3 scripts/check_bundle.py` before behavior changes.
- Preserve existing negative tests (deny, stale, pause, overspend, disabled adapters).
- Update the capability matrix, this roadmap, [decisions.md](decisions.md), and [18-handoff.md](18-handoff.md) when behavior changes.
- Mark proposed interfaces as proposed until tests prove them.
- Meet the [definition of done](15-testing.md).
- Actor identity is never taken from a request body. Retrieved web/repo text is task data, not policy. The building is an event projection. ChatDev pin stays `4fb2db0ea90375ce1059f44fe03ffbd191a7a169`. Simulated credits stay separate from real money.

```mermaid
flowchart TD
    M0["M0 Offline core delivered"] --> M1["M1 Control service"]
    M1 --> M2["M2 Org models ChatDev contract"]
    M1 --> M5start["M5 Intelligence adapters"]
    M1 --> M6read["M6 Read views"]
    M2 --> M3["M3 Isolated workers gateway"]
    M3 --> M4["M4 GitHub pilot"]
    M3 --> M5start
    M3 --> M6work["M6 Real work in HQ"]
    M4 --> M6work
    M3 --> M7["M7 Portfolio release"]
    M4 --> M7
    M5start --> M7
    M6work --> M7
```

## M0 — Offline foundation (delivered, v0.2.0)

Reference core; 13-department catalog; policy/model/project/watchlist templates; role prompts; Cursor rules; documentation; automated tests. Demonstrates governance, persistence and visual growth state. No live integrations or UI.

- [x] Python 3.12 standard-library CLI and SQLite persistence
- [x] CEO-approved policy revisions and scoped expiring grants
- [x] Action-bound, one-use, expiring approvals and idempotent mock execution
- [x] Integer-cent budgets with concurrent overspend prevention
- [x] Synthetic artifact acceptance, growth proposals, mock room provisioning
- [x] Supplied-metadata signal ingest with HTTPS, freshness, and dedup
- [x] Model profile selector with capability and data-class checks
- [x] Master Consultant heuristic scan and durable CEO proposal decisions
- [x] Explicitly disabled ChatDev, GitHub, and market adapters
- [x] 13-department catalog and role prompts as templates

## M1 — Governed local control service (delivered locally, v0.3.0)

**Maps to:** R01, R02, R03, R04, R14, R17 (auth). **Do not connect** ChatDev, GitHub, live models, or feeds.

**Acceptance:** authenticated owner grants one head authority on one project; head approves permitted subordinate work; forbidden action and self-escalation fail; revoked and stale work cannot dispatch; state survives restart. Keep the service on loopback during development.

**M1 done when:** handoff lists real commands, capability matrix says loopback API is implemented, live adapters still disabled, prior core tests plus new API/auth/delegation tests pass.

### M1-01: Record service/migration stack

- [x] Add **ADR-010** to [decisions.md](decisions.md): FastAPI, Alembic, SQLite-first, loopback bind, existing unittest suite remains the invariant gate
- [x] Record alternatives considered (stdlib `http.server`, Django) and why they were rejected
- [x] Add `fastapi`, `uvicorn`, and `alembic` to [pyproject.toml](../pyproject.toml); do not add provider SDKs
- [x] PostgreSQL remains planned for multi-worker; do not introduce it in M1
- [x] Update capability matrix in [README.md](../README.md) only after the service actually runs

### M1-02: Schema migrations for organization + identities

Replace ad-hoc `CREATE TABLE IF NOT EXISTS` in [company/core.py](../company/core.py) with a shared schema and versioned Alembic migrations covering current tables plus [03-data-model.md](03-data-model.md) entities M1 needs.

- [x] Shared DDL module used by the in-memory core and by Alembic
- [x] `identities` (principal_id, kind: owner | service, token hash, created_at, scopes) — root owner cannot be replaced by an agent
- [x] `departments` and `positions` seedable from [config/departments.json](../config/departments.json)
- [x] `projects` (id, brief, classification; GitHub IDs nullable until M4)
- [x] `delegations` (grantor, grantee, parent_id, actions, scopes, expiry, budget_cents, approval_rights, status)
- [x] Event envelope columns (`event_id`, `schema_version`, `actor_id`, `policy_version`, `correlation_id`) without breaking the existing audit hash
- [x] Migrate `consultant_proposals` rather than dropping it
- [x] Tests: existing suite still passes; CEO-mismatch still fails closed; new DB from migrations covers the overlapping tables

### M1-03: Authenticated owner and scoped service principals

- [x] Bind identity outside JSON bodies (Authorization bearer token)
- [x] Local owner bootstrap on first run; write recovery material to `.local/`, never to git
- [x] Service principals for AI CEO / department heads with explicit grants
- [x] Reject `actor=human-ceo` and any body identity field as proof of authority
- [x] Consultant adviser principal with read + propose only (R17 M1)
- [x] Tests: unauthenticated → 401; wrong principal on pause/policy → 403; body spoof of CEO does not grant CEO; consultant cannot decide own proposal; restart still knows the owner

### M1-04: Implement proposed API with schemas and idempotency

Implement [16-api-contract.md](16-api-contract.md) `/api/v1` on loopback.

- [x] Command envelope: `Idempotency-Key`, expected resource/policy version, typed payload
- [x] Responses: operation id, resource version, status, event correlation id
- [x] Status codes: 401 / 403 / 409 (stale) / 422 / 429 — **429 delivered in 0.3.42** (per-principal + IP buckets; see [16-api-contract.md](16-api-contract.md))
- [x] Same key + changed payload → reject; same key + same payload → replay original result
- [x] Keep mock dispatch only (`draft` / `review` / `prepare_pr`); adapters stay disabled
- [x] Service module `company/service.py`; tests in `tests/test_api.py`

### M1-05: Policy lifecycle

Today: propose + CEO approve only. Add:

- [x] Diff of before/after grant body
- [x] Approve / reject / withdraw
- [x] Immutable activation; rollback = new approved version restoring earlier content (never delete history)
- [x] Policy version bump invalidates outstanding approvals and rechecks queued work
- [x] Tests: stale base version → 409; reject/withdraw preserved; rollback does not erase intervening events; head cannot self-elevate

### M1-06: Parent/child delegation and delegated approval

Implement the 8-step decision algorithm in [04-governance.md](04-governance.md).

- [x] Child grant ⊆ parent (actions, projects, budget, data class, time)
- [x] Bounded redelegation depth; cycle/invalid parent rejected
- [x] Separate approval rights from execute rights
- [x] Explicit deny before allow; unknown scopes fail closed
- [x] **M1 story test:** owner authenticates → grants Engineering head on project P → head approves specialist `draft` on P → specialist mock-executes → head cannot approve policy → specialist cannot dispatch `prepare_pr` without grant → revoke head → queued specialist work will not dispatch

### M1-07: Audit export, pause/resume, backup/restore

- [x] `GET /events` cursor pagination (ACL = same as REST reads)
- [x] Pause stops new dispatch; resume is owner/CEO
- [x] `python3 -m company backup` / `restore` using the SQLite backup API; restore drill documented in [13-operations.md](13-operations.md)
- [x] Consultant: authenticated list/decide endpoints; stale-evidence rejection; revision request creates a new digest (does not mutate the old proposal) — stale-evidence covered in `tests/test_consultant.py` and `tests/test_m1.py` (0.3.46)

## M2 — Organization, models and ChatDev contract

**Depends on M1. Maps to:** R01, R05, R13, R18, R19, R20, R21. **Do not run live models.**

- [x] Load department/position catalog into persisted tables (templates become seed, not the source of truth)
- [x] Persist model profiles and versioned assignments
- [x] Selection order: task assignment → position override → department default → company default
- [x] Never broaden data classification on fallback; disabled profiles skipped with a clear error
- [x] Role benchmark fixtures (deterministic, no vendor claims) — P0.2:
      `config/benchmarks.example.json` and `GET /api/v1/benchmarks` (see M10-03).
- [x] Record the pinned ChatDev checkout (`config/upstream.lock.json`); validate `run_workflow` signature against [07-chatdev-integration.md](07-chatdev-integration.md). Fetching a live checkout remains a local operator step.
- [x] Adapter contract tests with a mock provider: WorkOrder in, isolated session name, usage metadata, cancel/fail mapping; no unapproved tools — `cancel`/`fail` covered in `tests/test_m2.py` (0.3.46)
- [x] Store work-order + workflow digests; final ChatDev message ≠ project acceptance
- [x] Hardware skill catalog, gap assignment, study/certify, and dispatch gate (R18). Live documentation fetch uses an approved HTTPS prefix allowlist (`config/learning-sources.example.json`); non-matching URLs are denied
- [x] Quality Control inspection gate before acceptance (R19)
- [x] Human Resources training roster and skill certification (R20)
- [x] Regular documented employee training, performance goals/reviews/trends, hire attributes (R21)

**Acceptance:** one mock workflow uses different eligible creator/reviewer profiles; incompatible data/capability routing fails clearly; no unapproved external tools execute. Upstream schema and output mapping are tested, not assumed. Hardware projects remain blocked until certified skills exist.

## M3 — Safe execution and real deliverables

**Depends on M1/M2. Maps to:** R03, R06, R12, R14, R16, R17. **This is the first live-model gate.** Do not skip this for a quick ChatDev demo. A live provider stays disabled until the owner supplies credentials; the boundary and mock provider must still be tested.

- [x] Isolated subprocess workers with parent-mediated gateway (no control-plane DB in worker); container runtime fail-closed until Docker image is built
- [x] Durable queue, leases, transactional outbox
- [x] Action gateway: recheck revocation/expiry/project/target/approval immediately before each external effect
- [x] Atomic budget reservation vs actual vs simulated credits (integer cents)
- [x] Artifact store outside SQLite; acceptance binds exact content hash; independent reviewer ≠ producer
- [x] Queue cancel and lease attempts; full crash/retry reconciliation still limited to mock execute idempotency
- [x] Live text model fail-closed unless a mock profile is used; configured live providers still raise NotImplementedError
- [x] Consultant: approved proposal becomes a separately authorized work order (consultant cannot execute). Bounded live AI review is not enabled.

**Acceptance:** one real document or code artifact produced and independently accepted (mock provider counts until a live model is configured); budget overspend/replay blocked; a worker cannot change policy or read another project's resources. Crash/retry reconciles output and costs.

## M4 — GitHub pilot

**Depends on M3. Maps to:** R06, R07, R08, R16. Live pilot write accepted on `athompson36/fs-corp-comp` (PR [#1](https://github.com/athompson36/fs-corp-comp/pull/1)).

- [x] GitHub App enrollment records; store immutable repo IDs; signed webhook ingress (`POST /api/v1/github/webhooks`) with delivery idempotency (live GitHub→host delivery still needs reachable HTTPS)
- [x] Allowed branch prefixes; per-task worktree paths; never overwrite the human workspace
- [x] Effect lifecycle live push/PR — `apply_github_effect` authorizes, records (repo+task+operation), then fail-closed live write until App credentials exist
- [x] Merge/deploy remain separate capabilities
- [x] Idempotency: repo + task + operation
- [x] Live adapter remains `NotImplementedError` until App credentials exist

**Acceptance:** local denial tests prove protected-branch, unrelated-repo, stale-head, and workflow-file writes fail before dispatch; duplicate dispatch does not create a duplicate effect record. Live PR on disposable enrolled repo `athompson36/fs-corp-comp` (id `1355366113`) applied via `apply_github_effect` / `scripts/exercise_github_effect.py`.

## M5 — Market intelligence

**Depends on M1/M3. Maps to:** R09. Live pilot feed approved on fs-dev: `github-blog` (`https://github.blog/feed/`), first poll applied with ingested signals.

- [x] One selected live feed adapter — `approve_feed_source` + `poll_market_feed` (fail-closed until an owner-approved live adapter exists)
- [x] Corrections linked to affected briefs
- [x] Impact brief with no auto-publish; cost recorded on the brief
- [x] Page instructions cannot amend policy
- [x] Live poll remains `NotImplementedError` until a source is approved
- [x] Skill-learning study uses the same supplied-metadata ingest as signals; `LearningAdapter.fetch` allowlists HTTPS prefixes from `config/learning-sources.example.json` (or `FS_CORP_LEARNING_SOURCES_FILE`)

**Acceptance:** a sourced event (supplied metadata or configured feed) yields one actionable brief with timestamps and affected project; duplicate feed entries create no duplicate work; page instructions cannot amend rules or trigger unauthorized publishing. Live poll on fs-dev: `scripts/exercise_feed_poll.py` / `verify_fs_dev_pilot.sh` against `github-blog`.

## M6 — CEO desk and growing headquarters

**Depends on M1 for reads; M3/M4 for real work. Maps to:** R10, R11, R15.

**Navigation:** CEO desk sidebar grouped **Home · Work · People · Money · More** with nested anchors (hybrid Home; Scorecard under Work).

- [x] First UI slice: CEO desk against the loopback API — before decorative building art
- [x] Views read persisted events; occupancy is not running-model count
- [x] Accessible 2D floor plan + list navigation; reduced motion
- [x] Facilities: costed proposal → approve → contractor provision → independent inspection → `room.built`
- [x] Growth credit once per unique accepted project; replay/retry cannot farm credits
- [x] Art/isometric animation — CEO desk isometric SVG from the same `headquarters()` rooms; rise animation respects `prefers-reduced-motion`; no invented occupancy; cosmic-glass chrome adopted; **P4 SVG furniture glyphs** from persisted `room_type` (photoreal art packs still deferred)
- [x] Track C marketing layout (0.3.59) — public token-styled `/welcome` landing with companion/desk CTAs; Caddy exact-path proxy; Marketing room types map to distinct `campaign` furniture from persisted floorplan data
- [x] Deeper marketing redesign (0.3.64) — self-hosted woff2 fonts, constellation motif, intentional motion with reduced-motion respect on `/welcome`; desk `campaign` furniture upgraded to podium + banner; no CDN fonts, photoreal art, or invented wings
- [x] Room detail — `GET /api/v1/headquarters/rooms/{id}` returns persisted tasks, staff, deliverables, simulated costs and related decisions; desk list/tiles open that panel; missing rooms fail closed
- [x] Consultant inbox: findings, evidence, approve/reject/revise (API + desk list)
- [x] Corporate HQ Phase 1 — runtime department/position editing and revision history
- [x] Corporate HQ Phase 2 — migration `0017_floorplans`, persisted grid rooms, department requirements, authenticated CRUD/default-plan API, overlap enforcement, and Desk warning chips; expansion isometric retained as the no-floorplan fallback
- [x] Corporate HQ Phase 3 — migration `0018_worker_identity`, validated sprite catalogs and HR/CEO-managed identity fields, joined worker cards, authenticated APIs, and honest clickable Desk markers
- [x] Corporate HQ Phase 4 — migration `0019_activity_projection`, idempotent event-derived work/review/meeting/context sessions, stale-session closure, company-read API, room-aware SSE frames, and reduced-motion-safe Desk badges
- [x] Corporate HQ Phase 5 — migration `0020_career_ladder`, seeded Engineering L1–L3 standards, evidence-backed promotion evaluation, HR proposals, CEO decisions, training targets, authenticated APIs, and minimal Desk ladder/pending-promotion views
- [x] Corporate HQ Phase 6 — migration `0021_staffing_proposals`, cooldown-limited evidence scans, pending-proposal deduplication, HR/CEO proposal authority, CEO/admin decisions, atomic approval-gated hires, authenticated APIs, and Desk approve/reject controls
- [x] Corporate HQ Phase 7 — migration `0022_divisions`, four persisted industry packs, consultant/CEO/seated-head proposals, CEO/admin atomic activation, division departments/skills/floorplans, open-work deactivation gates, authenticated APIs, and Desk controls
- [x] Corporate HQ Phase 8 — migration `0023_ceo_scorecard`, persisted-data-only CEO scorecard, optional snapshots, CEO/admin objective lifecycle, authenticated APIs, and Desk create/close controls
- [x] Desk IA aligned to five companion domains (0.3.67) — rail grouped Home · Work · People · Money · More; page sections reordered; hybrid Home keeps HQ high; Scorecard under Work; no ID renames or domain panes

**Acceptance:** one accepted project earns progress; justified expansion is approved and provisioned; a room opens real department data; restart/replay keeps room identity and count. Reduced-motion and list navigation work.

### M-HQ — Corporate headquarters phases

- [x] Phase 1: runtime departments and positions
- [x] Phase 2: persisted floorplans and requirements
- [x] Phase 3: worker identity and sprites
- [x] Phase 4: event-projected live activity
- [x] Phase 5: career ladders and promotions
- [x] Phase 6: approval-gated staffing proposals
- [x] Phase 7: divisions and industry packs
- [x] Phase 8: CEO scorecard and objectives

## M7 — Portfolio operations and release readiness

**Maps to:** R12, R13, remaining R14. Release criteria in [12-security.md](12-security.md) are the gate, not mock tests.

- [x] Memory ACLs and approved procedures
- [x] Provider benchmarks with recorded quality/latency/cost (fixtures until live providers exist)
- [x] Monthly budget periods as an additional cap; full forecast/refunds not implemented
- [x] Two concurrent projects with no cross-leakage or overspend
- [x] Backup/restore commands and operations notes
- [x] Measured SLOs — catalog + sourced `slo_observations`; remain `unmeasured` until an owner records a windowed sample; no invented met/breached targets
- [x] Consultant review cooldowns; independent before/after validation still requires a live change (P2 exposes `GET /api/v1/consultant/reviews` for cooldown honesty; no invented efficiency scores)
- [x] Explicit refusal of non-loopback binds; human approval still required before any deployment

**Acceptance:** two projects operate concurrently without cross-project data leakage or overspend; interruption/recovery tested; all claims in the capability matrix verified. Establish operational SLOs from measurement.

## M8 — Mobile CEO companion

**Depends on M1/M6. Maps to:** R02, R14, R22.

- [x] Dashboard read API aggregating company, projects, decisions, queues, owner inbox
- [x] Project list/detail and dispatch-brief with per-department budgets; dormant
      departments require project activation and vacant heads remain explicitly blocked
- [x] Head inbox read and grant/roster-checked dispatch assignment into the specialist queue;
      v0.3.51 desk and companion surfaces render catalog/seat/roster state and provide
      scoped assignment forms without inventing occupied seats
- [x] Additive cross-department request API persists explicit requesting/delivering
      departments, budget owner, due date, acceptance criteria, escalation path and budget;
      dormant delivery fails closed and only the seated delivering head or CEO/admin accepts
- [x] Owner inbox (`owner_requests`) with head escalation and CEO response
- [x] Unified decisions inbox; reuse existing approve/reject endpoints
- [x] SSE event stream; PWA polls as fallback
- [x] Tailscale bind via `--allow-remote` (documented; not public internet)
- [x] Mobile PWA in `companion/`; thin Expo shell in `companion-native/`
- [x] Push notifications — `register_push_subscription` / `notify_push` (HTTPS only; live VAPID send when keys configured); owner-inbox create attempts delivery
- [x] QR pairing with access levels (`read_only`, `user`, `admin`); desk issues QR; companion auto-redeems `#fs-pair`; optional Tailscale auth key on redeem
- [x] Workers tab — primary tab lists remote worker hosts (API `state`); create with one-time token; enable/disable/delete when CEO + `company.pause` (0.3.63); runbook in [25-fs-dev-deployment.md](25-fs-dev-deployment.md)
- [x] Companion shell + CEO spine (0.3.65) — five-domain Home · Work · People · Money · More
      navigation; Home Needs-you queue reuses persisted decisions and owner inbox with scoped
      inline actions; shared Syne/Manrope brand fonts align companion, desk and welcome
- [x] Work/People/Money structure (0.3.66) — Projects, Corporate, Workers and Organization
      default to local Browse views and group create/enroll/configure controls under Manage;
      Finance retains Overview · Invoices · Adjustments · Periods without a nested mode layer
- [x] Projects Browse split + medium polish (0.3.68) — Projects Browse uses a
      responsive list|detail split; detail holds the dispatch workspace; Clear
      selection returns the empty “Select a project” pane; Manage remains
      enroll/assign; Corporate, Workers and Organization get medium empty/section
      polish; no URL sync, Finance ModeSwitch or new APIs
- [x] Corporate/Workers Browse section consistency (0.3.69) — Corporate Browse
      lists use section-head + panel-empty; Workers title sits outside the list
      card; no groups, Org restructure, URL sync, Finance ModeSwitch or new APIs
- [x] Org Browse/Manage section-head consistency (0.3.70) — Organization
      catalog uses a Departments section-head; Manage form titles sit outside
      form cards; Head inbox/assign unchanged; no Manage groups, URL sync,
      Corporate groups, Finance ModeSwitch or new APIs
- [x] Corporate Browse clusters (0.3.71) — Strategy · Structure · People ·
      Coordination clusters with `cluster-head`; segmented tabs below 720px;
      Manage section-head titles for four forms; no URL sync, Manage groups,
      Finance ModeSwitch or new APIs
- [x] Projects list-row Clear-on-loading (0.3.72) — list rows use `span.muted`
      inside buttons; loading detail shows `detail-toolbar` with Clear
      selection; empty pane unchanged; no URL sync, Manage groups, Finance
      ModeSwitch or new APIs
- [x] Companion URL sync (0.3.73) — `?tab=` and `?project=` deep links with
      `replaceState`; unknown project clears silently; leaving Projects or Clear
      drops `project`; pairing hash unchanged; no Router, Manage groups,
      Finance ModeSwitch or new APIs
- [x] Manage visual groups (0.3.74) — shared `useWideViewport` +
      `ManageClusters` on Org/Corporate/Projects/Workers Manage; Corporate Browse
      uses shared hook; no URL sync, Finance ModeSwitch or new APIs
- [x] Empty-list unknown-project URL clear (0.3.75) — `projectsLoaded` gates
      silent unknown-`?project=` clear after successful refresh; failed fetch
      keeps deep link; no new APIs, Manage/Browse URL sync or Finance ModeSwitch
- [x] Mode/cluster/group URL sync (0.3.76) — `mode`/`cluster`/`group` deep
      links with App-owned state and replaceState; omit browse/strategy/default
      group; controlled panels; Workers token → `group=token`; pairing hash
      unchanged; no Router, Finance ModeSwitch or new APIs
- [x] Finance Browse/Manage (0.3.77) — Finance ModeSwitch + ManageClusters
      lists-vs-forms; finance in MODE_CAPABLE_TABS; `group` in browse+manage;
      close-period stays Browse in-row; no new APIs or Alembic revision
- [x] Desk Finance surface (0.3.78, companion-adjacent) — expand desk `#budget`
      into Finance label + summary/lists/forms/close; keep section id; desk-native
      long scroll; no ModeSwitch or new APIs
- [x] Companion finance URL polish (0.3.79) — drop dead Close-period Manage focus;
      cold-load/popstate use `defaultGroupFor(tab, mode)`; tsx `urlState` harness;
      no new APIs
- [x] Desk Finance polish (0.3.80, companion-adjacent) — session pause gate via
      `/api/v1/session`; openRoom simulated + reserved spend; `#budget`-scoped dump
      ban; no new APIs
- [x] Companion tab/mode URL flash (0.3.81) — batch tab/mode sibling resets in
      `selectTab` / `handlePanelModeChange`; remove lagging reset effects; extend tsx
      harness; no Router or new APIs
- [x] Desk Finance init-time mutate disable (0.3.82, companion-adjacent) — ship
      mutate controls disabled with visible `#finance-scope-notice`; call
      `setFinanceMutateEnabled(false)` at init; session/403 paths unchanged; no new APIs
- [x] Desk Organization session mutate gate (0.3.83, companion-adjacent) — ship
      Organization Manage fail-closed via session `organization.write`; seven
      `#departments` submit chips disabled at init with visible notice; shared session
      with Finance; 403 backup; no new APIs
- [x] Desk corporate write forms session gate (0.3.84, companion-adjacent) — ship
      Corporate write forms fail-closed via extended `organization.write` gate; three
      static submits + dynamic Close/Accept disabled at init with per-section notices;
      extended `setOrgMutateEnabled`; 403 backup; no new APIs
- [x] Desk remaining session gates (0.3.85, companion-adjacent) — ship
      People/Activate/promotions/staffing via `organization.write`; dispatch
      submit/recommend via `project.enroll` and `setDispatchEnrollEnabled`; README/
      VERIFICATION honesty; no new APIs
- [x] Finance open-next and pricing honesty (0.3.86) — ship explicit
      `POST …/open-next` after close; pricing honesty on finance summary; desk +
      companion Open next + hint; ADR-068; no Alembic; no auto-rollover
- [x] Consultant work-order measured before/after (0.3.87) — ship baseline/after ops
      snapshots; GET measurements list + detail; desk `#consultant` + companion Home
      Needs-you; ADR-069; Alembic 0029; no invented scores
- [x] Provider invoice allocations (0.3.88) — ship provider invoice headers + allocations;
      informational variance; desk `#budget` + companion Finance provider group; ADR-070;
      Alembic 0030; no Stripe/auto-adjust/billed mutate
- [x] Work-order measurement hardening (0.3.89) — co-commit baseline/after with replay
      writes; `json_extract` list filter; denied-scope GET test; ADR-071; no Alembic;
      no UI/auth change
- [x] ChatDev-in-worker depth (0.3.90) — opt-in Dockerfile `uv sync` at pin; deps label
      and `deps_ready` on status; gateway billed contract test; optional fail-closed smoke;
      ADR-072; no Alembic; no control-plane ChatDev install
- [x] ChatDev worker native build deps (0.3.91) — opt-in image installs build-essential +
      cairo headers for `uv sync`/pycairo; purge toolchain after; keep libcairo2; ADR-073;
      fs-dev deploy sets `FS_CORP_WORKER_CHATDEV=1`

**Acceptance:** over Tailscale or LAN HTTPS, owner issues admin QR, phone auto-configures, approves a proposal, dispatches a project brief, and responds to an owner request; read_only QR hides approve/pause; denial tests still pass.

## M9 — fs-dev deployment

**Depends on M1/M8. Maps to:** R02, R14, production operations.

- [x] Hybrid topology: native systemd control API on loopback, Caddy HTTPS edge, companion static, Docker workers scaffold only
- [x] NIC plan: `192.168.4.100` phase 1 (Caddy); `192.168.4.101` reserved phase 2 (documented)
- [x] Phone access via LAN `https://192.168.4.100` and optional Tailscale site block in Caddyfile
- [x] Security: API `127.0.0.1:8000` only; Caddy terminates TLS; `ufw.rules.example` denies LAN:8000
- [x] Idempotent `deploy/fs-dev/install.sh`, `fs-corporation-api.service`, Caddyfile, `env.example`
- [x] Health check `GET /api/v1/health` documented and verifiable on loopback and via Caddy
- [x] Worker Docker scaffold (`Dockerfile.worker`, `docker-compose.workers.yml`) with scratch-directory gateway (`python -m company.worker --envelope/--scratch`); image builds and dispatches on the same host, and workers stay `--network none` rather than binding `.101`
- [x] ADR-016; canonical runbook [25-fs-dev-deployment.md](25-fs-dev-deployment.md)
- [x] Phase 1 acceptance on physical fs-dev (`192.168.4.100`): install, API, Caddy, companion, pairing, Apple Web Push `applied`
- [x] Phase 2 (same-host): `FS_CORP_DEFAULT_WORKER_RUNTIME=container`, worker NIC `.101` presence in status, container labels; workers remain `--network none`
- [x] Phase 2 (follow-on): host gateway egress via `.101` (`FS_CORP_GATEWAY_EGRESS=worker_nic`, policy routing for `fs-corp`); dedicated second worker host still optional
- [x] Same-host worker plane: `worker_plane` on `/api/v1/workers/status` (healthy/degraded/unset, soft); verify script `--require-plane`

**Acceptance:** on a Debian host with static `192.168.4.100`, `install.sh` completes; `fs-corporation-api` is active; `curl` to loopback `/api/v1/health` returns 200; phone opens `https://192.168.4.100`, companion loads with same-origin API and owner token; port 8000 is not reachable from LAN; denial tests still pass. Container worker image builds locally; live adapter dispatch remains fail-closed.

## M10 — Audit remediation (2026-09-07)

**Depends on M1–M9.** Opened by the full-project audit at 0.3.41. Every item here is a gap
the audit confirmed against code, not a new feature. Nothing in M10 blocks the optional
tracks (TailscaleKit, second worker host, ChatDev egress).

### M10-01: Correctness and durability

- [x] **HTTP `429` and request throttling** (0.3.42). Per-principal sliding window on
      authenticated routes; per-IP window on webhook and pairing redeem; `/`, `/desk`, and
      `/api/v1/health` exempt. Tests in `tests/test_rate_limit.py`.
- [x] **Run migrations at startup** (0.3.43). File-backed `Company()` closes its first
      connection, runs `alembic upgrade head` via `company.migrate.ensure_migrations`, and
      fails closed if still behind head. `:memory:` databases skip Alembic (SCHEMA is
      authoritative). Concurrent openers of the same path are serialized. Test:
      `tests/test_migrate.py`.
- [x] **Record idempotency atomically with the effect it protects** (0.3.44). `Company.tx()`
      is re-entrant; `run_idempotent` runs the handler and inserts `command_idempotency` in one
      transaction; API `run()` uses it whenever an Idempotency-Key is present. Tests in
      `tests/test_idempotency_atomic.py`.
- [x] **Close the worker-completion transaction gap** (0.3.45). `Company.mark_worker_completed`
      finishes the run, marks the queue done, and emits `task.worker_completed` in one
      transaction; both subprocess and container runtimes use it. Test asserts a simulated
      crash rolls all three back.
- [x] **Add an idempotency-key retention policy** (P0.2). Default 7 days via
      `FS_CORP_IDEMPOTENCY_RETENTION_DAYS`; `Company.prune_idempotency_keys` +
      `POST /api/v1/ops/idempotency/prune`. Tests in `tests/test_m10_ops.py`.

### M10-02: Test gaps behind previously claimed items

- [x] **Adapter `cancel` / `fail` mapping tests** (0.3.46). `tests/test_m2.py` asserts shapes
      and that neither path sets `accepted`.
- [x] **Consultant stale-evidence rejection test** (0.3.46). `tests/test_consultant.py` (also
      covered earlier in `tests/test_m1.py`).
- [x] **Non-loopback bind refusal test** (0.3.46). `tests/test_service_edges.py` drives
      `python -m company.service --host 0.0.0.0` and asserts the refuse-closed exit. Starting
      a live server with `--allow-remote` is left to operator verification.
- [x] **SSE stream test** (0.3.46). Consumes frames from `GET /api/v1/events/stream`; each
      frame is `{seq, kind, at}` only. `FS_CORP_SSE_IDLE_SEC=0` ends the stream after one page
      so the suite does not hang.

### M10-03: Financial model completeness

- [x] **Separate actual billed cost from simulated credits** (0.3.48). Tables
      `billed_costs` / Alembic `0013`; live `invoke_model` writes a row with honest
      `amount_cents` (0 until priced) and `usage_tokens`. Mock does not write. Provider
      no longer labels token counts as cents. `status()` / desk expose `billed_cost_cents`
      separately from `simulated_spend_cents`.
- [x] **Model real revenue** (0.3.48). `revenue` table + CEO `record_revenue`;
      `revenue_cents` on status, never mixed into simulated totals.
- [x] **Give `benchmark_results` and `model_profiles` a read path** (P0.2).
      `list_model_profiles` / `list_benchmark_results`; `GET /api/v1/model-profiles` and
      `GET /api/v1/benchmarks`. Tests in `tests/test_m10_ops.py`.
- [x] **Role benchmark fixtures (deterministic, no vendor claims)** (P0.2).
      `config/benchmarks.example.json` + `seed_benchmarks`; read through list path.

### M10-04: Operator visibility and UI

- [x] **Fix the hanging companion build** (0.3.47 / companion 0.3.7). Abandoned
      `injectManifest`/`src/sw.ts` (Vite 6 hang). Switched to `generateSW` with push
      handlers in `public/sw-push.js` via Workbox `importScripts`; `vite-plugin-pwa`
      ^1.2.0; Node 18 crypto polyfill + Workbox `mode: "development"` so SW generation
      exits. `npm run build` emits `dist/sw.js` and `dist/sw-push.js`. Phone offline /
      update-on-reload still needs an owner smoke check after the next fs-dev install.
- [x] **Surface operational status in the UI** (0.3.50). Desk **Diagnostics** and companion
      Diagnostics tab probe `health`, `workers/status`, `model/status`, `github/status`,
      `push/status`, `chatdev/status`, `feeds`, `slos`, and `local-repos` in parallel; failed
      probes show unavailable rather than invented healthy state. Local repo candidates appear
      under Projects with tap-to-enroll.
- [x] **Display the version.** Desk rail footer `#desk-version` and companion strip above tabs
      show backend `GET /api/v1/health` → `version` (P5 / ADR-041). Diagnostics still probes health.
- [x] **Keyboard access for HQ room tiles.** Plan/iso tiles and worker markers are focusable
      (`tabindex`, `role="button"`) and activate on Enter/Space (P5).
- [x] **Replace remaining `window.prompt` in the companion** (P0.2). Inbox response,
      escalation, and project enroll use labeled forms; source assertion that `window.prompt`
      is absent from `App.tsx`.

### M10-05: Documentation and decision hygiene

- [x] **ADRs for four undocumented decisions:** GitHub webhook ingress, path-scoped Tailscale
      Funnel, the same-host worker plane, and the ChatDev adapter slices. Each shipped with a
      spec but no entry in [decisions.md](decisions.md). Added as ADR-021 through ADR-024,
      each recorded retroactively and marked as such.
- [x] **Keep plan checkboxes honest** (P0.2 convention). Documented in
      [15-testing.md](15-testing.md): when a plan `Status:` is `implemented`, leave step
      boxes unticked and rely on the Status line plus roadmap/`VERIFICATION.md` for
      completion claims. Do not mark roadmap `[x]` without a test or code path.

**Acceptance for M10:** no roadmap item is marked `[x]` without code or a test behind it;
`VERIFICATION.md` matches what the suite actually proves; and the test suite passes both
with and without a developer `.env` exported.

## M11 — Interactive Corporate World, Layered Sprites & Audit Closure (delivered locally, v0.3.92)

**Depends on M6, M8, M10.** Opened by the full-project audit at v0.3.91 to close remaining
version/scope/room-detail gaps, ship owner-directed backend follow-ups, build out the full
interactive headquarters graphics/sprite world across Desk and Companion, and prove it end-to-end.

- [x] **Audit closure & Desk scope gates** (`ADR-074`). Aligned `pyproject.toml`, `company/__init__.py`, and `companion/package.json` at `0.3.92`; fixed root-owner wildcard `*` scope lockout in Desk `applyFinancePauseFromSession()`; fail-closed `#default-floorplan-btn`, `#hq-architect-toggle`, and local-repo Enroll buttons under `organization.write` / `project.enroll`.
- [x] **Enriched persisted floorplan room detail** (`ADR-074`). `Company._room_with_org`, `headquarters()`, and `room_detail()` now return real department `tasks`, `queue`, `deliverables`, `model_assignments` (`models`), `activity`, `decisions`, `staff` with `sprite`, and integer-cent `costs` (`simulated_spend_cents`, `reserved_cents`), tagged `source: "persisted_events"`.
- [x] **Expanded validated sprite catalog** (`ADR-074`). Expanded `config/sprite-sets.json` to six validated corporate sprite sets (`default`, `executive`, `engineering`, `creative`, `quality`, `operations`) exposed at `GET /api/v1/sprite-sets` (`company.read`).
- [x] **Modular Desk Interactive HQ World & Sprite Engine** (`ADR-074`). Built `assets/hq/sprites.js`, `assets/hq/furniture.js`, `assets/hq/world.css`, and `assets/hq/world-engine.js` delivering depth-sorted Isometric Campus (floorplan + expansion annex/fallback), high-DPI 2D Tactical Blueprint, keyboard-accessible List, bespoke architectural SVG interiors for all 14 core room types + industry-pack rooms, layered character sprites with dashed neutral placeholder when unset, camera pan/zoom/fit/expand, floor switcher, layer toggles, authenticated SSE live updates (tail-primed + debounced), cross-department collaboration arcs, live Floorplan Architect mode (Add/Move/Delete), and Worker Sprite Customizer Studio; strict `prefers-reduced-motion` support.
- [x] **Companion PWA Interactive HQ World & Sprite Studio** (`ADR-074`). Built `companion/src/world/roomArt.ts`, `SpriteAvatar.tsx`, and `HqWorldView.tsx` integrated into `CorporatePanel` (Isometric + 2D Plan + List + Room Inspector + Worker Card + Sprite Studio), `OrgPanel` (sprite avatars), and `FinancePanel` (`refund` + CSV import).
- [x] **Owner-directed backend follow-ups** (`ADR-075`). Shipped `refund` finance adjustments (bounded, immutable `billed_costs`), atomic `POST /api/v1/finance/provider-invoices/import-csv`, allowlisted `POST /api/v1/learning/{assignment_id}/study-url`, and cooldown-gated `POST /api/v1/consultant/reviews/run`.
- [x] **Unit, full-stack HTTP E2E & live Chromium browser E2E** (`tests/test_hq_world_graphics.py`, `tests/test_owner_followups.py`, `tests/test_full_e2e.py`, plus live Chrome/Playwright E2E across `/welcome`, `/desk`, and paired Companion PWA).

## M12 — AI Recruiting Office, Per-Connection `$ USD` Limits, Tabbed CEO Desk & Interactive Full-Screen 3D HQ (delivered, v0.3.93)

- [x] **Alembic `0031_recruiting_and_interactions` & Backend Engine** (`ADR-082`, `company/recruiting.py`, `company/core.py`): `recruiting_candidates` & `employee_interactions` tables; fail-closed best-active-model selection; AI candidate generation with validated `config/sprite-sets.json` sprites; full pre-hire customization & transactional hiring into any job opening; direct advisory employee AI interactions backed by confirmed room meetings & tasks.
- [x] **Simple Dollar-Based API Usage Limits (`$ USD`)** (`ADR-082`): integer minor currency `spend_limit_cents` per connected AI agent API profile (`POST /api/v1/model-profiles/{id}/spend-limit`), enforced fail-closed (`403`) inside `Company.invoke_model()`, surfaced across CEO Desk (`assets/hq/settings-ui.js`), Companion PWA (`companion/src/AgentRoutingPanel.tsx`), and native API Manager (`company/api_manager_app.py`).
- [x] **Organized Tab-Grouped CEO Desk & AI Recruiting Office UI** (`ADR-082`, `assets/hq/recruiting-ui.js`, `assets/hq/desk-features.js`): 6 clean grouped workspace tabs (`HQ 3D Campus` default, `Recruiting & People`, `Work & Operations`, `Finance & Budgets`, `Agent APIs & Limits`, `Governance & System`, plus optional `All`) with dynamic sub-tabs and full AI candidate generation, sprite/trait/skill customization, and one-click hiring.
- [x] **Resizable / Full-Screen 3D HQ, Room Zoom, Live Meetings & Direct Employee Chat** (`ADR-082`, `assets/hq/world-3d.js`, `assets/hq/world-engine.js`, `assets/hq/world.css`): `Compact` / `Standard` / `Theater` / `Full Screen` + drag resize bar, enhanced architectural 3D furniture and articulated 3D sprite models, click-to-zoom Room HUD showing confirmed meetings/work/staff, click-to-talk Employee HUD with live AI chat and floating 3D speech bubbles, and live SSE Business Feed.
- [x] **Native `fs-tech.io` SSO & Live Demo Gateway** (`ADR-081`, `company/fstech_auth.py`): zero-key-pasting CEO Desk / Companion auth via `fs-tech.io` `Admin` / `Read-Only` permissions.
- [x] **Verification & Release Bundles**: `662/662` unit tests, `check_bundle.py`, `company.consultant`, Companion PWA build, full headless Chromium E2E, rebuilt v0.3.93 macOS/Windows installers & vault kits, live `fs-dev` deployment, and updated `fs-tech.io` live demo & Downloads Vault links.

## M13 — Guided Wizard Multi-Wave Execution, Local/GitHub Repo Browser, Brainstorming & Native Zero-Sign-In (delivered, v0.3.98–v0.4.1)

- [x] **Gemini 404 Auto-Recovery, 4×4 Hallway Campus, Edit Sidebar, Hover Help, Office Metrics & Custom Departments** (`ADR-087`, v0.3.98): automatic retired-model recovery + Boardroom multi-provider failover, persisted 4×4 hallway default floorplan with seated 3D postures, collapsible Campus Edit Mode sidebar, universal field hover popovers, event-backed Office Metrics, and Custom Department Builder.
- [x] **Native Desktop Zero-Sign-In Loopback Session** (`ADR-088`, v0.3.99): `HttpOnly; SameSite=Strict` HMAC loopback cookie bound to local owner `token_hash` with CSRF + anti-proxy guards and immediate API Manager key detection on native macOS/Windows installs while hosted deployments remain strictly fail-closed.
- [x] **Multi-Wave Project Wizard Execution, Universal Local/GitHub Repo Attachment & Collaborative Brainstorming** (`ADR-089`, `ADR-090`, v0.4.0–v0.4.1): topological multi-wave task execution (`POST /api/v1/projects/{id}/run-queued`), auto-opening Project Deliverables Drawer with readable worker deliverables, owner Local Drive Browser (desktop) + browser `webkitdirectory` folder upload (hosted, server drive strictly `403`), zero-token public GitHub URL inspection + inline `GITHUB_TOKEN` Connect/Disconnect, always-visible Work → Repositories browse button, and project-optional Collaborative Brainstorming (1–6 employees, `+ End & New Brainstorming`, fixed `Clear`, attendee search, live mid-meeting `Edit Attendees`, editable `$ USD` summary sidebar, and Pending Decisions 1-click approval).
- [x] **Verification & Release Bundles (`v0.4.1`)**: `696/696` Python tests, `check_bundle.py`, `company.consultant`, Companion PWA build (`0.4.1`), exhaustive Desktop + Hosted real Chromium Playwright E2E (`0px` overflow, `0` console/page/HTTP errors), 7 rebuilt installers/vault artifacts, and live `fs-dev` + `fs-tech.io` deployment.
- [x] **Over-The-Air (OTA) Software Updates (`ADR-091`, v0.4.2)**: Fail-closed SHA-256-verified OTA update engine (`company/ota.py`), 8 control-plane API routes (`/api/v1/ota/*`), `fs-tech.io` device-code Vault pairing (`0600` `ota-auth.json`), automatic pre-update SQLite backup + TOCTOU re-verification + Zip-Slip protection, CEO Desk top update pill & Software Updates panel (`assets/hq/ota-ui.js`), Desktop Launcher background checker + `fs-corporation update` CLI, hosted container `403` fail-closed isolation, `700/700` Python tests, and Desktop + Hosted Chromium E2E.
- [x] **3D Campus Audio, Worker Action SFX & Real-Time Multi-Voice Employee Speech (`ADR-092`, v0.4.3)**: Mute/Unmute toggle + Audio Mixer popover inside 3D Campus HUD, procedural Web Audio SFX for confirmed worker actions & SSE events (`footstep`, `typing`, `seat_arrive`, `meeting_chime`, `deliverable`, `qc_pass`, `hire_fanfare`, `chat_pop`, `alert_warn`), collision-avoiding register-aware unique voice casting per employee, animated 3D speaking halos, real-time Boardroom conversation playback & turn replay, and Direct 3D Employee HUD voice picker/test (`702/702` Python tests + Chromium E2E).
- [x] **Plain-Language App Shell Redesign on CEO Desk & Companion PWA (`ADR-093`, v0.4.4)**: Forward-ported the graphite-and-blue Inter five-place app shell (**Today · Office · Projects · People · Money + Settings**) onto `v0.4.3` without dropping any capability — integrating Boardroom Brainstorming, 3D Campus Audio/Voices, Brainstorming `project_kickoff` approvals, the 5-step Project Wizard, Repositories, Event-Backed Office Metrics, OTA Software Updates, and Native Desktop zero-sign-in loopback auth while keeping all legacy panels mounted under Advanced / `#/detail` with preserved IDs, scopes, and saved `#anchor` links.

## Suggested first production slice

Do not activate every department. Per [05-organization.md](05-organization.md):

1. Owner + hybrid CEO
2. Engineering head + creator
3. Quality Control inspector (required before acceptance)
4. Human Resources for training certification when skills are missing
5. One enrolled disposable fork
6. One modest file change, QC-inspected and independently accepted — exercised via `scripts/exercise_production_slice.py` on fs-dev (`app` completion + live PR)
7. Then Art/Marketing on the same project — dispatch briefs + mock drafts in the same exercise
8. Keep Product, Sales, Legal, and others as templates until a capacity case exists

Initial active catalog already marked: Executive, Engineering, Quality Control, Art, Marketing, Finance, Facilities, Human Resources.

## Master Consultant additions

- **0.2.0 delivered:** read-only heuristic scanner, local durable proposal submission/deduplication, CEO approve/reject and audit events
- **M1:** authenticated adviser scopes and decision endpoints; revision requests and stale-evidence handling
- **M3:** bounded AI review and isolated diagnostics against exact revisions; approved proposal to separately authorized work order
- **M6:** CEO consultant inbox with findings, evidence and decisions
- **M7:** measured workflow/model/organization efficiency reviews, trigger scheduling, proposal cooldowns and independent before/after validation

## Owner-supplied configuration (later milestones)

Selected GitHub repository/fork IDs and App installation; exact enabled provider/model IDs and credentials; actual spending caps; approved sources/watchlists; deployment target. Visual system is cosmic restraint with layered SVG room interiors and sprites; photoreal raster art packs remain optional/deferred. Do not infer remaining values from unrelated user history.

## Immediate next implementation task

**0.4.7 Job Lock Resolution & Prompt Fulfillment, Hideable 3D Right-Now List, Fill All Open Positions & Investment Paper-Trading / Broker Lab (ADR-096, Alembic `0033_investments`)** is implemented and verified on top of `0.4.6` (ADR-095). Remaining external/manual owner checks: signed OAuth session exchange for owner-chosen E*TRADE / broker / wallet live sandbox accounts after PoC validation, physical phone Web Push delivery, and native Windows host installer interactive check.
