# Proposed API contract — loopback implementation

Base path `/api/v1`. Implemented by `python3 -m company.service` bound to `127.0.0.1`. This is not a trusted remote API. Actor identity comes from a bearer token. Request bodies may not supply owner/CEO identity; a payload `actor` field is ignored.

The service also exposes public read-only HTML shells outside `/api/v1`: the companion/desk
paths described below and `GET /welcome`, a cosmic-glass landing with links to `/` and `/desk`.

The "Required authority" column is the scope checked at the route. Some routes apply a
**further** identity check inside `company/core.py`; those are listed under
[Checks beyond the route scope](#checks-beyond-the-route-scope). A caller holding only the
listed scope can still receive 403 from those routes.

| Method and route | Purpose | Required authority |
|---|---|---|
| GET /health | Liveness probe: `{ok, version, db}`. No bearer token | — |
| GET /company | Current company and pause state | company.read |
| GET /dashboard | CEO dashboard: stats, projects, decisions, queues, inbox count | company.read |
| GET /projects | List enrolled projects with summary stats | company.read |
| GET /local-repos | List `local repos/` folder candidates (enrolled flag) | company.read |
| GET /local-drive/status | Check whether owner local-drive browsing is permitted (`desktop_mode` only; `allowed: false` on hosted) | company.read |
| GET /local-drive/browse | Browse directories on owner local drive (`path` query; fails closed `403` on hosted or sensitive OS/credential dirs) | company.read (desktop only) |
| GET /local-drive/inspect | Inspect local folder files, tech stack, Git metadata, and parsed manifest dependencies (untrusted task data) | company.read (desktop only) |
| POST /local-drive/native-pick | Open native OS folder chooser dialog (macOS/Windows/Linux) and inspect selected folder | project.enroll (desktop only) |
| POST /local-drive/register | Explicitly record owner authorization for a selected local folder path in audit history | project.enroll (desktop only) |
| GET /github-pat/status | Check whether `GITHUB_TOKEN`/`GH_TOKEN` is configured in API Manager local vault/env (no secret returned) | company.read |
| GET /github-pat/repos | List private and public GitHub repositories readable by `GITHUB_TOKEN` (no GitHub App needed) | company.read |
| GET /github-pat/inspect | Inspect a private/public GitHub repo's root files, README excerpt, and parsed dependencies (`repo=owner/name`) | company.read |
| POST /github-pat/pull | Shallow clone/pull a private or public GitHub repo to local drive using ephemeral auth header (never stored in `.git/config`) | project.enroll |
| POST /projects/wizard/preflight | Read-only check of all project start dependencies (active company, policy grants, seats, onboarding compliance, API routing, integer-cent budget headroom, acyclic DAG, repo access) | project.enroll |
| POST /projects/wizard/launch | Atomic launch fulfilling owner-approved dependencies, transitioning dispatches to `assigned`, queueing & executing ready worker tasks with SHA-256 deliverables and independent QC | project.enroll |
| POST /meetings/ceo-message | Post an interactive CEO prompt mid-brainstorming meeting and auto-extend turn cap for team replies | project.enroll |
| POST /meetings/synthesize | Synthesize collaborative brainstorming transcript into an editable project kickoff plan + live preflight dependencies | project.enroll |
| POST /meetings/approve-plan | 1-click approve & start project directly from the editable Meeting Summary Sidebar | project.enroll |
| POST /meetings/queue-decisions | Queue the synthesized brainstorming plan & start dependencies into CEO Pending Decisions Inbox | project.enroll |
| POST /meetings/decisions/{id}/decide | Approve (with optional edited `$ USD` budgets) or dismiss a queued `project_kickoff` decision | project.enroll |
| GET /projects/locks | List every locked/blocked item across all open projects with actionable fix metadata | company.read |
| POST /projects/fulfill-prompt | Plain-text job prompt that creates or unlocks a job and fulfills all resolvable locked items (staffing, dormant activation, policy grants, onboarding/hardware skills, dispatch assignment, execution, independent QC) | project.enroll |
| GET /projects/{id}/locks | Inspect all locked items currently holding up a single project | company.read |
| POST /projects/{id}/locks/fix | Correct a single locked item directly from the Locked Items page with optional owner-edited fields | project.enroll |
| POST /projects/{id}/fulfill-prompt | Fulfill all resolvable locked items on an existing project using owner text prompt guidance | project.enroll |
| POST /tasks/{id}/request-qc | Trigger an independent Quality Control inspection by a seated QC principal (never CEO or task producer) | project.enroll |
| POST /learning/{id}/complete-and-certify | Document study evidence under the assigned learner and independently certify it (`reviewer != learner`) | organization.write |
| POST /employees/{id}/certify-training | Complete and independently certify all due onboarding/development training for an employee | organization.write |
| POST /recruiting/fill-all-open-positions | Fill every open position (heads and specialist roles, globally or per `department_id`) with optional AI + starter roster fallback and automatic onboarding certification | organization.write |
| GET /investments/overview | Investment departments status, pretend/live portfolios with metrics, snapshots, learnings, and broker/wallet connector readiness | company.read |
| POST /investments/departments/activate | Activate Investment Research, Portfolio Strategy, and Investment Risk departments, place HQ rooms, and optionally staff them | organization.write |
| POST /investments/portfolios/propose | Propose a pretend-money (`mode="paper"`) portfolio with integer-cent allocation weights | project.enroll |
| GET /investments/portfolios/{id} | Portfolio holdings, sparklines, trend snapshots, trade ledger, learnings, allocation breakdown, and PoC readiness | company.read |
| POST /investments/portfolios/{id}/approve-paper | Owner approves and allocates pretend cash into a proposed paper portfolio | project.enroll |
| POST /investments/portfolios/{id}/paper-trade | Execute a pretend-money buy or sell trade with integer-cent and micro-unit accounting | project.enroll |
| POST /investments/portfolios/{id}/refine | Run a market-learning & strategy refinement review across Research, Portfolio Strategy, and Risk | project.enroll |
| POST /investments/portfolios/{id}/risk-review | Run Investment Risk concentration & drawdown review | project.enroll |
| POST /investments/portfolios/{id}/qc-audit | Run independent Quality Control accounting & paper/live separation audit | project.enroll |
| POST /investments/portfolios/{id}/promote-live | Graduate a PoC-verified paper portfolio to owner-gated live mode (fails closed until all PoC checks + vault keys pass) | company.pause |
| POST /investments/portfolios/{id}/live-orders | Propose a bounded real-money order checked against PoC graduation, vault keys, per-order cap, and daily cap | company.pause |
| POST /investments/live-orders/{id}/decide | Approve or reject a pending live order (live wire dispatch remains fail-closed unless `FS_CORP_LIVE_TRADING_ENABLED=true`) | company.pause |
| POST /investments/quotes/refresh | Fetch real-time HTTPS quotes (Yahoo Finance stocks/ETFs, CoinGecko crypto), persist ticks, and append trend snapshots (honest fail-closed errors if offline) | project.enroll |
| POST /investments/quotes/manual | Record explicit `manual` or `replay_fixture` quotes and append trend snapshots | project.enroll |
| GET /investments/connectors | List E*TRADE, Alpaca, Schwab, Coinbase, Kraken, EVM & Solana wallet connector statuses (masked vault readiness only) | company.read |
| POST /investments/connectors/{id}/configure | Save non-secret connector environment, enabled flag, and dollar caps (rejects secrets with `403`) | company.pause |
| GET /projects/{id} | Project detail, tasks, timeline, dispatches, locked items | company.read |
| GET /decisions/inbox | Unified pending policy, consultant, expansion items | company.read |
| GET /owner-inbox | Owner feedback/escalation requests (optional `status` query filter) | company.read |
| POST /owner-inbox | Create owner request (heads need `owner.escalate`) | owner.escalate |
| POST /owner-inbox/{id}/respond | CEO response to open request | company.pause |
| POST /push/subscriptions | Register an HTTPS Web Push endpoint | company.pause |
| POST /push/subscriptions/{id}/revoke | Revoke a push subscription | company.pause |
| GET /push/status | VAPID configuration summary (public key when set) | company.read |
| GET /push/subscriptions | List active CEO push subscriptions | company.read |
| POST /push/notify | Send a test/owner Web Push to active subscriptions | company.pause |
| GET /workers/status | Container worker readiness: Docker/scratch/image, `default_runtime`, `gateway_egress`, `worker_plane` (`same_host_nic` healthy/degraded/unset), optional flat `worker_nic_*`, `remote_hosts` (registry heartbeat state; never tokens) | company.read |
| GET /worker-hosts | List registered remote hosts + state | company.read |
| POST /worker-hosts | CEO create host (`label`, https `base_url`); returns one-time `token` | company.pause + CEO |
| POST /worker-hosts/{id}/enable\|disable | CEO enable/disable | company.pause + CEO |
| DELETE /worker-hosts/{id} | CEO delete | company.pause + CEO |
| POST /worker-hosts/{id}/heartbeat | Host token auth (`Bearer` or `X-Worker-Host-Token`); optional meta JSON | host token |
| GET /worker-hosts/{id}/jobs | List jobs for this host (`status` query, default queued) | host token |
| POST /worker-hosts/{id}/jobs/{job_id}/claim | Claim lease; returns job, queue payload, worker command `envelope`, and `egress: {mode, docker_network}`; never returns allowlist hostnames | host token |
| POST /worker-hosts/{id}/jobs/{job_id}/gateway | Relay only `gateway_check`, `execute_mock`, or `store_artifact` for a claimed, unexpired job; `invoke_model` is denied; successful calls renew while still claimed and artifacts use the control-plane task root | host token |
| POST /worker-hosts/{id}/jobs/{job_id}/renew | Extend the lease for a claimed, unexpired job without executing a gateway operation | host token |
| POST /worker-hosts/{id}/jobs/{job_id}/complete | Body `{status, result?, runtime?}` → completed/failed; `runtime=remote_container` records a container that actually started; failure releases non-cancelled queue work for redispatch | host token |
| POST /projects/{id}/dispatch-brief | Dispatch project brief to department heads | project.enroll |
| GET /projects/{id}/dispatch-options | Parameter key: templates, presets, max_cents, department statuses | project.enroll |
| POST /projects/{id}/dispatch-recommend | Advisory mock→live recommend/autofill payload (never dispatches) | project.enroll |
| POST /ops/idempotency/prune | Delete `command_idempotency` rows older than retention (default 7 days) | company.pause |
| GET /settings | Catalog of allowlisted company settings with effective value, source, type, editable, restart_required | company.read |
| PATCH /settings | Update editable non-secret settings overlay (`payload.updates` map) | company.pause |
| POST /settings/reset | Delete overlay row(s) for allowlisted editable keys (`payload.keys` or `payload.all_overlay`) | company.pause |
| GET /settings/secrets-status | Configured/missing status for host secret env vars (no values returned) | company.read |
| GET /model-profiles | List configured agent API / model profiles (`profiles` with `credential_configured`), `active_keys` (masked vault/env status), `presets`, `providers`, `thinking_levels`, `capabilities_catalog`, and `data_classifications` | company.read |
| POST /model-profiles | Create or update any agent API profile (OpenAI-compatible, Anthropic, Gemini, Ollama/LM Studio/vLLM, custom HTTP agent, mock; env-only `credential_ref`) | model.assign |
| PUT /model-profiles/{id} | Create or update a named agent API profile | model.assign |
| POST /model-profiles/{id}/toggle | Enable or disable a model profile (`payload.enabled`) | model.assign |
| POST /model-profiles/{id}/thinking | Quick-switch thinking/reasoning level (`off`\|`low`\|`medium`\|`high`\|`max`) | model.assign |
| GET /model-usage | Persisted token usage, per-profile & global token budgets (`FS_CORP_TOKEN_BUDGET`), utilization %, cost cents, and recent invocations from `billed_costs` | company.read |
| DELETE /model-profiles/{id} | Delete an unassigned model profile (fail closed if assigned to any active role) | model.assign |
| POST /model-profiles/{id}/probe | Check honest readiness / optional live provider endpoint probe (`payload.live`) | company.read |
| POST /model-profiles/seed-defaults | Non-destructively seed starter profiles from `config/models.example.json` | model.assign |
| GET /model-assignments | List active assignments (`current`), full hierarchical role routing matrix (`roles` across company, departments, positions, employees, custom scopes), and `history` | company.read |
| POST /model-assignments | Assign any configured agent API profile to any role (`scope_kind`: `company`\|`department`\|`position`\|`employee`\|`task`, `scope_id`, `profile_id`) | model.assign |
| DELETE /model-assignments/{scope_kind}/{scope_id} | Clear direct role pin via a versioned row so the role inherits parent routing | model.assign |
| GET /model-routing/resolve | Simulate/resolve effective enabled agent API for `department_id`, `position_id`, `employee_id`, `task_id`, `capability`, and `classification` | company.read |
| POST /model-routing/auto-assign | Auto-create/enable ready preset profiles from active API Manager vault / host env keys and assign `company:default`, all departments, and `master-consultant` (`payload.overwrite_existing`, default false) | model.assign |
| GET /benchmarks | List recorded benchmark results (optional `role` query) | company.read |
| GET /events/stream | SSE audit events (cursor query param). Each frame carries `{seq, kind, at}` only; fetch bodies from `GET /events` | audit.read |
| POST /company/pause | Stop new dispatch | company.pause |
| POST /company/resume | Resume dispatch | company.resume |
| GET /departments | Organization and effective head assignments | organization.read |
| GET /governance | Read-only governance summary: `paused`, active `policy`, recent `versions`, `proposals`, and `delegations` | company.read |
| POST /delegations | Propose bounded responsibility grant | delegation.propose |
| POST /delegations/{id}/revoke | Revoke a grant and dependent scopes | delegation.revoke |
| POST /policy-proposals | Submit versioned diff | policy.propose |
| POST /policy-proposals/{id}/decision | Approve/reject/withdraw exact proposal | policy.approve |
| GET /policy-proposals/{id}/diff | Before/after grant diff | policy.propose |
| POST /policy/rollback | Activate a new version restoring earlier content | policy.approve |
| POST /projects | Enroll a selected project; hardware if `platform` or `domain=hardware` | project.enroll |
| GET /projects/{id}/skills | Platform, skill gaps, learning assignments | company.read |
| POST /projects/{id}/tasks | Queue a scoped task | task.create |
| POST /tasks/{id}/dispatch | Dispatch authorized mock execution in-process | task.dispatch |
| POST /tasks/{id}/dispatch-worker | Isolated worker dispatch. Payload: `worker_id`, `scratch_root`, `runtime`, `approval`, optional `worker_host_id`. Without id, if `FS_CORP_PREFER_REMOTE_WORKERS` then first ready remote (else 422 if none); otherwise same-host runtime from `FS_CORP_DEFAULT_WORKER_RUNTIME` | task.dispatch |
| POST /tasks/{id}/quality-inspect | Quality Control pass/fail on the exact artifact | quality.inspect |
| POST /tasks/{id}/accept | Accept exact artifact after a passing QC inspection | artifact.accept |
| GET /hr/development | Employee roster (with sprites), learning assignments, and acquired skills | organization.read |
| POST /employees | Hire with position, attributes and background; assign pertinent training | organization.read |
| GET /employees/{id} | Employee record | organization.read |
| GET /employees/{id}/training | Documented training file and due skills | organization.read |
| POST /training/schedule | Reassign overdue training for active employees | organization.read |
| POST /employees/{id}/goals | Set a performance goal | organization.read |
| POST /employees/{id}/reviews | Record an independent performance review | organization.read |
| GET /employees/{id}/performance | Score trend and goals | organization.read |
| GET /employees/{id}/ladder | Current/next career level, standards, and pending promotion records | organization.read |
| GET /promotions | Promotion records, optionally filtered by `status` | organization.read |
| POST /employees/{id}/promotions | Propose a promotion with a captured evidence evaluation | organization.write |
| POST /promotions/{id}/decision | Approve/reject a pending promotion | organization.write |
| GET /staffing-proposals | Staffing proposals, optionally filtered by `status` | organization.read |
| POST /staffing-proposals | Create an evidence-backed staffing proposal | organization.write + HR/CEO |
| POST /staffing-proposals/scan | Run the cooldown-limited staffing-gap scan | organization.write + HR/CEO |
| POST /staffing-proposals/{id}/decision | Approve/reject; approved hires require evidence fields and execute atomically | organization.write + CEO/admin companion |
| GET /industry-packs | List persisted industry-pack templates | organization.read |
| GET /divisions | List divisions, modes, linked departments and activation history | organization.read |
| POST /divisions/proposals | Propose a minimal/full division | organization.write + consultant/CEO/seated head |
| POST /divisions/{id}/activate | Atomically activate a proposed division | organization.write + CEO/admin companion |
| POST /divisions/{id}/deactivate | Deactivate when linked departments have no open work | organization.write + CEO/admin companion |
| POST /model-assignments | Propose role/provider assignment | model.assign |
| GET /signals | List ingested market intelligence signals (limit query param, 1–200) | company.read |
| POST /signals | Record source evidence | intelligence.ingest |
| GET /impact-briefs | List impact briefs (no auto-publish) | company.read |
| POST /impact-briefs | Propose a brief from a signal (`signal_id`, `project_id`, `affected_summary`, `recommended_action`, `cost_cents`, `authority`) | intelligence.ingest |
| POST /signals/{id}/correct | Mark linked briefs corrected (`payload.note`) | intelligence.ingest |
| POST /learning/{id}/study | Record HTTPS study evidence for a skill assignment | intelligence.ingest |
| POST /learning/{id}/study-url | Fetch allowlisted HTTPS documentation via `LearningAdapter.fetch` and record study evidence (fail closed on disallowed hosts; task data only) | intelligence.ingest |
| POST /learning/{id}/certify | Independent certification of study evidence (HR or CEO) | artifact.accept |
| POST /expansions | Cost facilities work | facilities.propose |
| POST /expansions/{id}/decision | Approve exact plan | facilities.approve |
| GET /events | Cursor-paginated audit/activity (`limit`, default 50; optional `project_id`) | audit.read |
| GET /activity | Open event-projected HQ activity sessions by default (`status=open|closed`) | company.read |
| GET /events/stream | SSE cursor frames (`seq`, `kind`, `at`, optional projected `room_id`) | audit.read |
| GET /headquarters | Event-projected rooms, floorplans (`active_floorplan_id`, `open_activity_count`), departments, and unmet requirements | company.read |
| GET /headquarters/rooms/{id} | Persisted tasks, queue, staff (with sprites), model assignments (`models`), deliverables, simulated + reserved costs, activity sessions, and decisions for one floorplan or expansion room (`source: "persisted_events"`) | company.read |
| GET /sprite-sets | List validated worker sprite set catalogs (`default`, `executive`, `engineering`, `creative`, `quality`, `operations`) from `config/sprite-sets.json` | company.read |
| GET /company/api-connection | Detect whether any active API key (API Manager local `0600` vault or host env) or enabled keyless local model is connected; masked metadata only | company.read |
| POST /company/auto-generate-workforce | Fail-closed (403 without active API connection); idempotently staffs all 14 HQ departments with 16 curated staff, 3D sprites, appointed heads & active-API role routing | organization.write + CEO/admin companion |
| POST /company/auto-generate-workflow | Fail-closed (403 without active API connection); installs bounded policy grant, enrolls software/hardware project, runs live connected-API dispatch planning, tasks, SHA-256 deliverables & independent QC (honors hardware skill gates) | project.enroll + CEO/admin companion |
| POST /projects/{id}/github-enrollment | Enroll upstream/fork repo IDs and branch policy | project.enroll (CEO or admin companion) |
| POST /projects/{id}/github-assign | Paste upstream github.com address; create/reuse `{repo}-corp`; enroll | project.enroll (CEO or admin companion) |
| GET /github/status | GitHub App connectivity + `webhook_secret_configured` (no secrets returned) | company.read |
| POST /github/webhooks | Signed GitHub App webhook ingress (HMAC; no bearer) | webhook secret |
| GET /model/status | Model provider connectivity (no secrets returned) | company.read |
| GET /chatdev/status | ChatDev opt-in readiness: pin, `home_set`, `configured`, `pin_verified`, `control_plane_allowed`, `worker_live_ready`, `worker_image_chatdev` (may include `deps_ready` bool from `org.fs_corporation.chatdev_deps`), `worker_egress_mode`, `allowlist_configured`, `allowlist_count`, `worker_egress_ready`, `docker_network_configured`, workflow path; optional `pin_check_skipped` / `allowlist_error` (no secrets; no host list) | company.read |
| GET /feeds | List market feed sources (status: approved/paused/revoked) | company.read |
| POST /feeds | Approve or re-approve an HTTPS feed URL (`payload.id`, `payload.url`) | project.enroll (CEO) |
| POST /feeds/{id}/pause | Pause an enrolled feed (poll denied until re-approved) | company.pause (CEO) |
| POST /feeds/{id}/revoke | Revoke an enrolled feed (poll denied until re-approved) | company.pause (CEO) |
| POST /feeds/{id}/poll | Poll an **approved** feed and ingest signals | company.pause (CEO) |
| GET /finance/summary | Gross/net billed, adjustments, revenue, open budget period; informational `provider_invoice_variance_cents` (open provider invoices only; does not change net billed) | company.read |
| GET /finance/billed-costs | Creditable billed lines + remaining_creditable_cents | company.read |
| GET /finance/invoices | List internal invoices | company.read |
| GET /finance/invoices/{id} | Invoice detail with lines | company.read |
| POST /finance/invoices | Create invoice for `[period_start, period_end)` | company.pause (CEO) |
| GET /finance/adjustments | List `void` / `partial_credit` / `refund` adjustments | company.read |
| POST /finance/adjustments | Post `void`, `partial_credit`, or `refund` (`billed_cost_id`, `reason`, `amount_cents` for partial/refund) bounded by remaining creditable | company.pause (CEO) |
| GET /finance/budget-periods | List periods with closed flag/snapshot | company.read |
| POST /finance/budget-periods | Set budget period | company.pause (CEO) |
| POST /finance/budget-periods/{id}/close | Close period with auditable snapshot | company.pause (CEO) |
| POST /finance/budget-periods/{id}/open-next | Open successor period after close | company.pause (CEO) |
| GET /finance/provider-invoices | List provider invoice headers with allocated/unallocated/variance cents | company.read |
| GET /finance/provider-invoices/{id} | Provider invoice detail with allocation lines (estimated, allocated, variance per line) | company.read |
| POST /finance/provider-invoices | Create provider invoice (`provider`, `external_id`, `total_cents`, `issued_at`, optional `note`) | company.pause (CEO) |
| POST /finance/provider-invoices/import-csv | Atomically import provider invoices from CSV (`provider,external_id,total_cents,issued_at[,note]`); rolls back entire batch on invalid or duplicate rows | company.pause (CEO) |
| POST /finance/provider-invoices/{id}/allocations | Allocate billed line (`billed_cost_id`, `allocated_cents`); reject over-total, duplicate line, line on another open invoice, void invoice | company.pause (CEO) |
| POST /finance/provider-invoices/{id}/void | Void provider invoice header (releases lines for re-allocation; does not mutate billed costs) | company.pause (CEO) |
| GET /remote-access | VPN/pairing status and `pairing_levels` catalog | company.read |
| POST /remote-access/pairing | Issue one-time pairing QR (`payload.access_level`: `read_only`, `user`, `admin`) | company.pause (owner only) |
| POST /remote-access/redeem | Redeem ticket for scoped companion token (no auth) | — |
| POST /remote-access/revoke/{principal_id} | Revoke a paired companion service principal | company.pause (owner only) |
| GET /slos | SLO catalog and latest sourced observation (or unmeasured) | company.read |
| POST /slos/{id}/observations | Record a sourced, windowed measurement | company.pause |
| POST /consultant-proposals | Submit an evidence-backed proposal | consultant.propose |
| GET /consultant-proposals | List consultant proposals | consultant.read |
| GET /consultant/reviews | List consultant review cooldown rows (honesty; no invented efficiency scores) | consultant.read |
| POST /consultant/reviews/run | Trigger a cooldown-gated Master Consultant heuristic review (`payload.scope` / `cooldown_hours`); proposals still require CEO approval | consultant.propose or consultant.decide |
| GET /work-orders/measurements | List consultant work orders with baseline/after summary and deltas | consultant.read or company.read |
| GET /work-orders/{id}/measurements | Baseline/after frozen ops counters and arithmetic deltas | consultant.read or company.read |
| GET /work-orders/{id}/replays | List append-only work-order replay ledger rows | company.read |
| POST /work-orders/{id}/complete-outcome | Freeze an outcome for later identical-digest replay | company.pause (CEO) |
| POST /work-orders/{id}/replay | Return prior outcome for matching `workflow_digest` without re-executing ChatDev | company.pause (CEO) |
| POST /consultant-proposals/{id}/decision | CEO approve/reject | consultant.decide |
| POST /consultant-proposals/{id}/revise | New digest; does not mutate the old proposal | consultant.propose |

Remote pull agents default to mock completion. Setting
`FS_CORP_REMOTE_WORKER_RUNTIME=container` on the agent opts into a worker container that
uses claim `egress.mode`: `none` runs with `--network none`; `allowlist` uses the claim's named
Docker network only when the agent's local allowlist is non-empty and that network exists,
otherwise the agent completes the job as failed. The claim never carries allowlist hostnames
or file paths. Missing/blank, `bridge`, and `host` network names are coerced to `none` by the
control plane. The agent relays only allowlisted gateway operations over its host-token API.

HTML surfaces: `GET /welcome` is the public landing, and `GET /` plus its alias `GET /desk`
serve the CEO desk from FastAPI (no auth for the shell pages; the API reads they perform still
require a bearer token). The aliases let the fs-dev Caddy edge serve the companion PWA at `/`,
the desk at `/desk`, and reverse-proxy `/welcome` to FastAPI.

## Unauthenticated routes

Six routes intentionally skip the bearer check. Every other route requires both a valid token
and a scope.

| Route | Why | How it is protected |
|---|---|---|
| `GET /` and `GET /desk` | HTML shell only, contains no data | All data fetches from the page carry a token |
| `GET /welcome` | Public read-only landing with links to the companion and desk | Contains no company data or mutation |
| `GET /api/v1/health` | Liveness probe for systemd, Caddy, and the native companion | Returns only `ok`, `version`, `db` |
| `POST /api/v1/github/webhooks` | github.com cannot present a bearer token | HMAC `X-Hub-Signature-256` against `GITHUB_WEBHOOK_SECRET`; unsigned or mismatched requests are rejected |
| `POST /api/v1/remote-access/redeem` | The caller has no token yet — redeeming is how it gets one | Single-use hashed ticket with an expiry |

## Rate limiting (HTTP 429)

In-process sliding window (`company/rate_limit.py`), enforced by middleware before the route
handler. Over-limit responses are `429` with body `{"detail": "rate limit exceeded"}` and a
`Retry-After` header (seconds).

| Surface | Key | Default | Override |
|---|---|---|---|
| Authenticated `/api/v1/*` | Resolved bearer principal | 120 requests / 60 s | `FS_CORP_RATE_LIMIT_AUTH`, `FS_CORP_RATE_LIMIT_WINDOW_SEC` |
| `POST /api/v1/github/webhooks`, `POST /api/v1/remote-access/redeem` | Client IP | 60 requests / 60 s | `FS_CORP_RATE_LIMIT_UNAUTH`, same window |
| `GET /`, `GET /desk`, `GET /welcome`, `GET /api/v1/health` | — | **Exempt** — never 429 | — |

Unauthenticated requests that are not webhook/redeem (for example a missing bearer on a
protected route) are not counted; they fail with 401 as usual. Limits are per process and
reset on restart. Tests inject a tighter policy via `create_app(..., rate_limit=...)`.

## Checks beyond the route scope

These routes pass the scope check above and then apply a further identity check in
`company/core.py`. Holding the scope alone is not sufficient.

| Route | Scope | Additional requirement |
|---|---|---|
| `POST /push/subscriptions`, `GET /push/subscriptions` | company.pause / company.read | CEO principal, or an identity of kind `service` (a paired companion). A non-CEO sees only its own subscriptions |
| `POST /push/subscriptions/{id}/revoke` | company.pause | CEO, or the principal that owns the subscription |
| `POST /owner-inbox` | owner.escalate | CEO, or a principal registered in `identities` |
| `POST /feeds`, `POST /feeds/{id}/poll` | project.enroll / company.pause | CEO principal (`_ceo`) |
| `POST /projects/{id}/github-enrollment` | project.enroll | CEO or `companion-admin-*` (`_ceo_or_admin_companion`) |
| `POST /projects/{id}/github-assign` | project.enroll | CEO or `companion-admin-*`; live GitHub App; same-owner `{repo}-corp` |
| `POST /projects/{id}/dispatch-brief` | project.enroll | CEO or `companion-admin-*` |
| `GET /projects/{id}/dispatch-options` | project.enroll | CEO or `companion-admin-*` (read-only catalog; no writes) |
| `POST /projects/{id}/dispatch-recommend` | project.enroll | CEO or `companion-admin-*`; advisory only; live may bill via `invoke_model` |
| `POST /remote-access/pairing`, `POST /remote-access/revoke/{principal_id}` | company.pause | CEO principal (`_ceo`). The route table says "owner only" because the owner *is* the CEO principal by default; the code compares against the CEO id, not an `owner` kind. `paired_devices` on `GET /remote-access` is likewise CEO-only and returns `[]` for others |
| `GET /employees/{id}/training`, `GET /employees/{id}/performance`, `GET /hr/development`, `POST /employees`, `POST /training/schedule`, `POST /employees/{id}/goals`, `POST /employees/{id}/reviews` | organization.read | `_hr_or_ceo`: the CEO, or an actor `people:<title>` where title is `HR Director`, `People Director`, or `Training Specialist`. `GET /employees/{id}` additionally allows the employee reading their own record |
| `POST /employees/{id}/promotions` | organization.write | `_hr_or_ceo`; an employee cannot propose their own promotion |
| `POST /promotions/{id}/decision` | organization.write | `_ceo_or_admin_companion`; the proposal must still be pending and its from-level must match current state |
| `POST /divisions/proposals` | organization.write | Consultant principal, CEO, or principal occupying an active department-head seat |
| `POST /divisions/{id}/activate`, `POST /divisions/{id}/deactivate` | organization.write | `_ceo_or_admin_companion`; deactivation also rejects open linked work |
| `PATCH /settings`, `POST /settings/reset` | company.pause | `_ceo_or_admin_companion`; read-only companion levels receive 403 |

## Status endpoint responses

Status routes return more than their one-line purpose suggests. No secret values appear in any
of them.

- **`GET /workers/status`** — `docker_available`, `scratch_configured`, `scratch_writable`,
  `image`, `image_present`, `container_dispatch_ready`, `default_runtime`, plus two nested
  objects. `worker_plane` is `{mode, ip, present, state, reasons}` where `state` is `healthy`,
  `degraded`, or `unset`; it is advisory and never blocks dispatch. `gateway_egress` is
  `{mode, egress_active, egress_table}` plus `egress_source_ip`, `egress_ready`, and
  `egress_blockers` when relevant, and `worker_nic_ip` / `worker_nic_present` when
  `FS_CORP_WORKER_NIC_IP` is set. Those two duplicate the plane values and are retained for
  compatibility. `remote_hosts` lists registered remotes with `state` of `ready` / `stale` /
  `disabled` (never tokens); status-only — dispatch remains same-host.
- **`GET /chatdev/status`** — `pin`, `home_set`, `configured`, `pin_verified`,
  `control_plane_allowed`, `worker_live_ready`, `workflow` (a path string), and optional
  `pin_check_skipped`. `worker_image_chatdev` is `null` when Docker is unavailable or the image
  inspect fails; otherwise `{image, enabled, pin?, deps_ready?}` read from image labels
  (`deps_ready` is `true` when `org.fs_corporation.chatdev_deps` is `"1"`).
- **`GET /github/status`** — `configured`, `live`, `webhook_secret_configured`, and
  `funnel_webhooks` (`{opt_in, path, public_url, cli}`). When live it adds `app_slug`, `app_id`,
  `installation_id`, and `account`; on failure it adds `error`.
- **`GET /model/status`** — hot-syncs the local `0600` API Manager key vault and accepts optional
  `?probe=true`; top-level `configured`, `live`, and `active_providers` summarize across separate
  `openai`, `anthropic`, and `gemini` objects, each `{configured, live}` plus optional `error`,
  `base_url`, `models_available`. Top-level `base_url` is set when OpenAI or Gemini is live.
- **`GET /push/status`** — `{configured: false, live: false}` when VAPID is unset. When
  configured it adds `contact`, `public_key`, and `application_server_key` (URL-safe base64 for
  `PushManager.subscribe`).
- **`GET /remote-access`** — `vpn`, `public_url`, `recommended_url`, `companion_url`,
  `tailnet_ipv4`, `tailscale_cli`, `auth_key_configured`, the `pairing_levels` catalog (each with
  `scopes` and `summary`), and `paired_devices`. `paired_devices` is populated for the CEO and
  an empty list otherwise.
- **`GET /company`** — the `company.status()` fields (`mode`, `policy_version`, counts,
  `simulated_spend_cents`, `billed_cost_gross_cents`, `billed_adjustment_cents`,
  `billed_cost_cents` (net of refunds), `revenue_cents`, `rooms`, `audit_valid`)
  merged with `paused`. Simulated, billed, and revenue totals are never summed together.
- **`GET /settings`** — `items[]` with `key`, effective `value`, catalog `default`, `source`
  (`overlay` \| `env` \| `default`), `type`, `editable`, `restart_required`, and `description`.
  Includes editable runtime knobs and read-only host-bound keys (`FS_CORP_LAN_IP`,
  `FS_CORP_WORKER_NIC_IP`, `FS_CORP_GATEWAY_EGRESS`). Resolution order: overlay wins when
  set, else non-empty env, else catalog default (ADR-036).
- **`GET /settings/secrets-status`** — `secrets[]` with `name` and `configured` only; never
  values or file contents. `*_FILE` keys are configured when the path is set and the file exists.

## Command envelope

Each mutation uses an Idempotency-Key header plus a body containing expected resource/policy version and typed payload. Derive requester identity from the session/service token. Approval commands include proposal digest, decision and reason. Reject changed payloads under the same idempotency key.

Return operation ID, resource version, status and event correlation ID. Validation errors should identify the field and a safe explanation. Use 401 for unauthenticated, 403 for unauthorized, 409 for stale/conflicting state, 422 for invalid input and 429 for rate/queue limits. Do not include credentials or raw private content in errors.

**Implementation status:** 401, 403, 409, 422, and 429 are implemented and tested. See
[Rate limiting](#rate-limiting-http-429) for the 429 policy.

## Concurrency

Use optimistic resource versions and transaction-level budget reservation. Long work returns 202 with an operation resource. Event consumers resume using persisted cursors; SSE/WebSocket events must pass the same project ACLs as REST reads. Never use an event stream as the only persistence mechanism. The current loopback service persists in SQLite and emits SSE at `/api/v1/events/stream`. The mobile PWA polls every 15 seconds as a fallback.

## Approval binding

The production binding includes authenticated principal, company/project/repository IDs, action, branch or target SHA, artifact/workflow digest, max spend, current effective grant/policy versions and expiry. The reference core binds a smaller mock payload and is not sufficient for real GitHub/deployment operations.

## v0.3.93 Recruiting, Per-Connection `$ USD` Spend Limits & 3D Employee Interaction Endpoints (ADR-082)

All write routes require authentication, scope checks, and `Idempotency-Key` headers and fail closed when read-only, disconnected, or over dollar spend limit (`403`).

| Method & Path | Scope | Purpose |
| --- | --- | --- |
| `POST /api/v1/model-profiles/{profile_id}/spend-limit` | `model.assign` | Set or clear a simple USD dollar usage cap (`spend_limit_usd` or integer `spend_limit_cents`; `0` = unlimited) for an AI agent API connection. |
| `GET /api/v1/recruiting/openings` | `organization.read` | Return vacant head seats, open/filled positions, active departments, `api_connection`, and ranked `best_model`. |
| `GET /api/v1/recruiting/candidates` | `organization.read` | List persisted recruiting candidates (optional `?status=draft\|hired\|dismissed`). |
| `POST /api/v1/recruiting/generate-candidates` | `organization.write` | Synthesize 1–5 candidates via the best available active AI model (`count`, optional `department_id`, `position_id`, `focus_notes`, `profile_id`). Fails closed (`403`) if no active API connection is available. |
| `PATCH /api/v1/recruiting/candidates/{candidate_id}` | `organization.write` | Customize candidate `display_name`, `headline`, `background`, `personality_traits`, `skills`, `communication_style`, `work_style`, `sprite`, `target_department_id`, `target_position_id`, and `assign_as_head`. |
| `POST /api/v1/recruiting/candidates/{candidate_id}/hire` | `organization.write` | Atomically hire a candidate into their chosen opening, create/assign position, apply sprite & traits, optionally appoint vacant head, emit `recruiting.candidate_hired`, and return `employee_id` + `room_id`. |
| `POST /api/v1/recruiting/candidates/{candidate_id}/dismiss` | `organization.write` | Mark a draft recruiting candidate as dismissed. |
| `GET /api/v1/employees/{employee_id}/interactions` | `organization.read` | Fetch persisted CEO ↔ Employee interaction history (`?limit=20`). |
| `POST /api/v1/employees/{employee_id}/interact` | `organization.write` | Send an interactive message/directive to an employee inside the 3D HQ window using their assigned (or best active) AI model grounded in confirmed room tasks & meetings. Advisory only; records real `billed_costs` and emits `employee.interaction`. |
| `GET /api/v1/auth/mode` | public | Report whether native `fs-tech.io` SSO (`ADR-081`) is enabled and current session status. |
| `POST /api/v1/auth/fstech-login` / `fstech-logout` | public | Establish or clear `HttpOnly` `fstech_corp_session` cookie validated against `fs-tech.io`. |
| `POST /api/v1/model-profiles/repair-retired` | `model.assign` | Detect enabled profiles pointing at retired models (e.g., `gemini-2.5-pro`) and upgrade them to live verified provider models (`model.profiles_repaired` audit event). |
| `GET /api/v1/metrics/office` | `company.read` | Return event-backed Overall Office, Per-Department, and Individual `harmony`, `efficiency`, `quality`, `readiness`, and `health_index` scores with provenance evidence counts (`?period_days=30&department_id=&employee_id=`). |
| `POST /api/v1/projects/wizard/preflight` | `project.enroll` | Read-only dependency gate checking company active state, unique project ID, policy grant coverage, dormant department status, integer-cent budget headroom, hardware platform readiness, and acyclic task dependency DAG. |
| `POST /api/v1/projects/wizard/launch` | `project.enroll` | Idempotent atomic launch: enrolls project, optionally appends scoped policy grant & activates dormant departments, dispatches integer-cent department budgets, creates cross-department dependency requests, and optionally links a private repository assignment. |
| `POST /api/v1/org/departments` / `PATCH /api/v1/org/departments/{id}` | `organization.write` | Create or update custom departments with `context`, `rules`, `goals`, `chain_of_command` (acyclic `parent_department_id`), `accent_color`, `starter_positions`, and `auto_place_room`. |
| `GET /api/v1/local-drive/status` | `company.read` | Report whether server-side local drive browsing is enabled (`desktop_mode` only), host roots, and registered/browser-uploaded local projects. |
| `GET /api/v1/local-drive/browse` / `inspect` / `POST …/native-pick` / `register` | `project.enroll` | Owner-only local filesystem browsing, dependency inspection, native OS picker, and local project registration. Strictly fails closed (`403`) on hosted/remote servers. |
| `POST /api/v1/local-drive/upload-folder` | `project.enroll` | Accept a browser-picked folder snapshot (`webkitdirectory`) safely under `<data_dir>/uploaded-projects/<slug>`, skipping hidden/secret/binary files via `repo_gateway.allowed()`, for hosted and desktop project attachment. |
| `GET /api/v1/github-pat/status` / `repos` / `inspect` / `POST …/pull` | `project.enroll` | Inspect public GitHub repos (zero token) or list/inspect/ephemerally pull private GitHub repos via `GITHUB_TOKEN` (no GitHub App required). |
| `POST /api/v1/github-pat/connect` / `DELETE /api/v1/github-pat/connect` | `model.assign` | Validate a GitHub PAT live against `/user` and save/clear `GITHUB_TOKEN` in the owner's writable `0600` secrets file (falls back to `<data_dir>/secrets.env` if host mount is read-only). Never returns the raw token. |
| `POST /api/v1/projects/{project_id}/run-queued` | `project.enroll` | Execute pending queued tasks for a project across topological dependency waves and run independent Quality Control on produced deliverables. |
| `POST /api/v1/meetings/update_participants` / `ceo-message` / `synthesize` / `approve_plan` / `queue_decisions` | `company.read` / `project.enroll` | Collaborative Brainstorming actions: edit attendees live mid-meeting (`1..6` employees), post CEO interjections, synthesize editable `$ USD` plans & start dependencies, 1-click approve & launch, or send to Pending Decisions Inbox. |
| `POST /api/v1/meetings/decisions/{decision_id}/decide` | `project.enroll` | Approve (with optional inline edited `department_budgets`) or reject a queued brainstorming `project_kickoff` decision from CEO Pending Decisions. |
| `GET /api/v1/ota/status` / `POST /api/v1/ota/check` | `company.read` | Return cached OTA status or live-check the signed-checksum manifest (`FS_CORP_OTA_MANIFEST_URL`) comparing SemVer against installed version and recommending the host OS installer. |
| `POST /api/v1/ota/auth/device/start` / `poll` / `login` / `DELETE /api/v1/ota/auth` | `company.pause` | Pair or disconnect an FS-Tech Downloads Vault session strictly in `0600` `<data_dir>/ota/ota-auth.json` (never returned to browser). Fails closed `403` on hosted deployments. |
| `POST /api/v1/ota/download` / `POST /api/v1/ota/apply` | `company.pause` | Idempotent (`Idempotency-Key`) streaming download with mandatory same-origin, exact 64-hex SHA-256, and byte-size checks; `apply` re-verifies SHA-256 on disk (TOCTOU defense), backs up `company.db`, emits `ota.applied`, and launches the native installer (`dry_run: true` supported). Fails closed `403` on hosted deployments. |
| `GET /api/v1/workers/blueprint/template` | `organization.read` or `company.read` | Return documented `format_version: 1` custom worker `.md` starter template plus active departments, sprite sets, and model profiles (`?raw=1` returns downloadable `text/markdown`). |
| `POST /api/v1/workers/blueprint/preview` | `organization.read` | Read-only validation & preview of a custom worker `.md` blueprint and optional base64 PNG/WebP/JPEG sprite image against live DB state (zero side effects). |
| `POST /api/v1/workers/custom` | `organization.write` (+ `model.assign` if `model_profile` set) | Idempotent (`Idempotency-Key`) atomic creation of a fully developed custom worker (profile, roles, optional head appointment, career level, layered sprite, validated custom sprite image BLOB, model pin, initial goals, `worker.custom_blueprint_created` audit event). Returns `201`. |
| `GET /api/v1/workers/{employee_id}/blueprint.md` | `organization.read` | Export any persisted employee as a round-trippable `format_version: 1` `.md` blueprint attachment. |
| `GET /api/v1/workers/{employee_id}/sprite-image` | `company.read` or `organization.read` | Stream persisted custom PNG/WebP/JPEG sprite image bytes with `ETag` (`304` support), `X-Content-Type-Options: nosniff`, and `Content-Security-Policy: default-src 'none'`. |
| `POST /api/v1/org/architect/chat` | `organization.write` | Interactive AI Room & Department Architect chat agent drafting department `context`, `rules`, `goals`, `mission`, `room_type`, `starter_positions`, and 1–6 ideal employees matched to appropriate departments. Fails closed (`403`) without an active AI connection; logs real billed costs and emits `org.architect_chat`. |
| `POST /api/v1/org/architect/apply` | `organization.write` | Idempotent (`Idempotency-Key`) execution of an owner-confirmed room/department/hiring plan: creates or updates the department with persisted `context`/`rules`/`goals`, places the room on the 3D HQ floorplan, and auto-hires selected AI or human employees to their target departments, positions, and optional head seats (`org.architect_applied`). |
| `POST /api/v1/workers/{employee_id}/sprite-image` / `DELETE …/sprite-image` | `organization.write` | Idempotently upload/replace (`sprite_image_base64`, `filename`) or remove a worker's custom sprite image BLOB (falling back to their layered SVG/3D sprite). |

## Department repository commands

Owner-only GET /api/v1/repository-work lists assignments, templates and local options. Query github=true for installation repositories, rid for a diff and file list, or rid and name for an individual UTF-8 file. POST /api/v1/repository-work/{action} requires an Idempotency-Key and a Command envelope. Assign takes source, key, department, mode, brief, criteria, budget in cents and optional project, activate and proposal. Further actions require id, head and revision from the latest read. Commands include assign, save, draft, inspect, approve, merge, pr and close. Save requires path and content. Draft takes instructions and a path for completion or optional context for proposals. Stale revisions return 409. Check result.error for billed model responses that produced no usable file.
