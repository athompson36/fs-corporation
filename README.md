# FS-Corporation — Cursor starter

A persistent AI corporation inspired by ChatDev: CEO governance, delegated department heads, mixed-model teams, controlled project forks, market intelligence, and a headquarters that grows with accepted work.

**Beta 0.4.1** delivers multi-wave **Project Wizard** worker execution across dependent tasks (`POST /api/v1/projects/{id}/run-queued` + auto-opening **Project Deliverables Drawer** displaying readable worker deliverables, attached repos, and department dispatches), effortless **Brainstorming Employee Assignment** (fixes `Clear` snap-back, normalizes employee IDs, adds attendee search, `+ End & New Brainstorming` to close stale meetings, and live mid-meeting `Edit Attendees` via `POST /api/v1/meetings/update_participants`), and universal **Local Folder & GitHub Repo Assignment** across both Native Desktop and Hosted Web (browser-native folder upload via `webkitdirectory` while keeping server drive browsing strictly `403` fail-closed on hosted deployments, zero-token public GitHub URL lookup, inline `GITHUB_TOKEN` Connect/Disconnect in the repo modal backed by writable `0600` secrets fallback, an always-visible `Browse Local Drive / GitHub Repos` toolbar button on Work → Repositories, and raised default authenticated rate limit `1200/min`; `ADR-090`).

**Beta 0.4.0** upgrades the **Project Wizard** to fulfill every start dependency and immediately start worker execution (auto-wiring active API Manager models, auto-staffing vacant department head seats, completing & certifying required onboarding through official HR review, amending non-wildcard policy grants, transitioning dispatches to `assigned`, queueing tasks, producing SHA-256 deliverables, and triggering independent Quality Control), adds an owner-only **Local Drive Project Browser** (`desktop_mode` only, fail-closed on hosted servers; supports Git & non-Git folders with native OS picker and dependency parsing), adds **GitHub PAT Private & Public Repo Reader** (`GITHUB_TOKEN` in API Manager — no GitHub App required — with private repo browsing, dependency inspection, and credential-free ephemeral clone/pull), and upgrades Boardroom into a **Collaborative Brainstorming Room** (1–6 employees across any departments, no pre-created project required, interactive live CEO interjections, live right-hand **Meeting Summary & Start Dependencies Sidebar** with editable `$ USD` projected budgets and 1-click **✓ Approve & Start Project** or **Send to Pending Decisions** with inline budget editing; `ADR-089`).

**Beta 0.3.99** adds zero-sign-in **Local Desktop Loopback Session** authentication (`HttpOnly; SameSite=Strict` HMAC session cookie bound to the local owner's identity hash, strict CSRF/origin + anti-proxy guards) for installed macOS and Windows desktop builds (`desktop_launcher.py`), so native desktop users never face an `fs-tech.io` login prompt or token paste and keys saved in **API Manager** are detected immediately in the CEO Desk while hosted/remote deployments stay strictly fail-closed (`ADR-088`).

**Beta 0.3.98** fixes Google Gemini retired-model `404` handling with automatic replacement resolution and Boardroom multi-provider failover, introduces the guided **5-Step Project & Delegation Wizard**, adds universal **Field Hover Info Popups** (descriptions + clickable examples), seats 3D employees at their office desks and around the central Conference Room table on the persisted **4×4 Hallway Default Floorplan**, tucks campus editing controls into a collapsible **Campus Edit Mode Sidebar** hidden by default, adds event-backed **Office Metrics** (Overall, Per-Department, and Individual Harmony/Efficiency/Quality/Readiness), and adds a **Custom Department Builder** (context, rules, goals, acyclic chain of command, starter positions, and auto-placed HQ room).

**Beta 0.3.97** adds [department repository work](docs/08-github-cursor.md#department-repository-work). Open Work → Repositories to assign a GitHub or local project, review proposals and approve an exact revision before merging.

**Earlier releases include v0.3.92 with Interactive Corporate HQ World, Layered Sprites, Audit Closure & Owner Follow-Ups (modular `/static/hq/*` Isometric Campus + 2D Tactical Blueprint + Floorplan Architect + Sprite Studio + SSE on Desk; matching Companion `HqWorldView` & Sprite Studio; 6 validated sprite sets at `/api/v1/sprite-sets`; enriched floorplan `room_detail`; root-owner `*` Desk session gate fix + floorplan/local-enroll fail-closed gates; `refund` adjustments; atomic provider invoice CSV import; allowlisted study-URL fetch; cooldown-gated consultant review trigger; ADR-074 & ADR-075; no Alembic), v0.3.91 with ChatDev worker native build deps (opt-in image installs
build-essential + cairo headers for `uv sync`/pycairo; purge toolchain after sync; keep
`libcairo2`; ADR-073), v0.3.90 with ChatDev-in-worker depth (opt-in Dockerfile `uv sync` at pin; `org.fs_corporation.chatdev_deps` label; `deps_ready` on `/chatdev/status`; gateway billed contract test; optional fail-closed smoke; no control-plane ChatDev install; no Alembic), v0.3.89 with Work-order measurement hardening (co-commit baseline/after with replay writes; `json_extract` list filter; denied-scope GET test; no Alembic; no UI/auth change), v0.3.88 with Provider invoice allocations (provider invoice headers + allocations onto immutable `billed_costs`; variance informational on summary/list/detail; desk `#budget` + companion Finance Browse/Manage provider group; Alembic 0030; no Stripe/auto-adjust/billed mutate), v0.3.87 with Consultant work-order measured before/after (baseline/after ops snapshots on authorize/complete; GET measurements with arithmetic deltas; desk `#consultant` + companion Home Needs-you; Alembic 0029; no invented scores), v0.3.86 with Finance open-next budget period (`POST …/open-next` after close; pricing honesty on finance summary; desk + companion Open next + hint; no Alembic; no auto-rollover), v0.3.85 with Desk remaining session gates (Activate/promotions/staffing organization.write; dispatch submit/recommend project.enroll; README/VERIFICATION honesty; no new APIs), v0.3.80 with Desk Finance polish (session pause gate via /api/v1/session; openRoom simulated + reserved spend; #budget-scoped dump ban; no new APIs), v0.3.79 with Companion finance URL polish (drop dead Close-period Manage focus; cold-load/popstate use mode-aware defaultGroupFor; tsx urlState behavioral harness; no new APIs), v0.3.78 with Desk Finance surface (expand `#budget` into Finance label + structured summary/lists/forms/close; section id unchanged; desk-native long scroll; no ModeSwitch or new APIs), v0.3.77 with Finance Browse/Manage (ModeSwitch + ManageClusters lists-vs-forms; finance in MODE_CAPABLE_TABS; `group` in browse+manage; close-period stays Browse in-row; no new APIs), v0.3.76 with mode/cluster/group companion URL sync (`mode`/`cluster`/`group` query params with App-owned state, replaceState, omit defaults, controlled panels; pairing hash unchanged; no new APIs), v0.3.75 with empty-list unknown-project URL clear (`projectsLoaded` gates silent unknown-`?project=` clear after successful projects refresh; failed fetch keeps deep link; no new APIs), v0.3.74 Manage visual groups on Organization, Corporate, Projects and Workers via shared `useWideViewport` + `ManageClusters` (labeled scroll ≥720px; segmented group tabs below; no URL sync or API changes), v0.3.73 companion URL sync for `?tab=` and `?project=` deep links (`replaceState`; unknown project clears silently; leaving Projects or Clear drops `project`; pairing hash unchanged), v0.3.72 Projects Browse list-row `span.muted` and Clear-on-loading (detail-toolbar while loading; empty pane without Clear), v0.3.71 Corporate Browse clusters (Strategy · Structure · People · Coordination) and narrow-viewport segmented tabs plus light Manage section-head titles, Organization Browse/Manage section-head consistency, Corporate/Workers Browse section consistency, companion Projects Browse list|detail split and medium Work/People shell polish, desk five-domain IA and companion Work/People Browse–Manage structure and Corporate HQ Phases 1–8 complete, including a public cosmic-glass `/welcome` page and marketing `campaign` furniture, a persisted-operations CEO scorecard and governed objectives, approval-gated divisions/industry packs, staffing proposals, career ladders/promotions, live activity projection, worker identity, floorplans, and runtime organization editing + prior organization roster/head handoff UI + local-repos candidates + Diagnostics + phone GitHub assign-by-address + billed cost/revenue tables + companion PWA build (generateSW) + worker-completion transaction + atomic idempotency + Alembic-on-startup + HTTP 429 + same-host worker plane on `.101` + live github.com Funnel webhooks (ping+push) + impact-brief API + live GitHub pilot + model/feed adapters + Docker/container workers + Web Push + ChatDev worker live path (control-plane deny by default) + optional ChatDev worker image labels on `/chatdev/status` + P4 worker-host registry/heartbeat + SVG HQ furniture + TailscaleKit stub + P5 shared tokens/version/HQ keyboard.** Projects Browse uses a responsive list|detail split with dispatch in the detail pane and Clear selection; Manage remains enroll/assign. Corporate Browse uses Strategy · Structure · People · Coordination clusters with cluster-head labels and segmented tabs below 720px (shared viewport hook); Manage groups on Org/Corporate/Projects/Workers; Workers title sits outside the list card; Organization Browse uses a Departments section-head and Manage form titles sit outside form cards; Finance uses Browse/Manage with Overview · Invoices · Adjustments · Periods in Browse and create forms in Manage. Billed model pricing needs `FS_CORP_MODEL_CENTS_PER_1K_TOKENS` (or profile rate); remote pull agents default to mock completion and can opt into fail-closed container execution through a host-token gateway relay. Opt-in `FS_CORP_PREFER_REMOTE_WORKERS` auto-places on the first ready remote when `worker_host_id` is omitted (fail closed). Remote claims now carry the company ChatDev egress policy; container agents use a named allowlisted Docker network only when locally ready and otherwise fail the job, while `none` remains `--network none`.

Start with [START_HERE.md](START_HERE.md), then open [the Cursor workspace](fs-corporation.code-workspace). Copy the prompt from [CURSOR_KICKOFF.md](CURSOR_KICKOFF.md) into Cursor Agent.

## Run in under a minute

From the extracted project root, using Python 3.12 or newer:

```bash
python3 -m company demo
python3 -m company status
python3 -m unittest discover -s tests -v
python3 scripts/check_bundle.py
```

The demo uses the standard library. API, migration, and desk tests need `python3 -m venv .venv && source .venv/bin/activate && pip install -e .`. Then `python3 -m company.service --host 127.0.0.1 --port 8000`.

On Windows use `py -3.12` in place of `python3`. The demo creates `.local/company.db`, approves a sample delegation, produces and accepts a synthetic deliverable, approves construction, and provisions a second virtual room. Rerunning the completed demo leaves its completed state intact. Use `--db .local/another-demo.db` for a fresh run.

## Included

| Component | Status |
|---|---|
| Department repository assignments | Private Git snapshots, proposals, file edits, independent AI inspection, owner approval, fast-forward or approved GitHub PR. Requires Git and configured models for inspection. |
| SQLite company state and event history | Implemented locally |
| CEO-approved policy revisions and scoped grants | Implemented locally, including reject/withdraw/rollback |
| Loopback FastAPI control service with bearer tokens | Implemented on 127.0.0.1; not a remote trust boundary |
| Parent/child delegation and delegated approvals | Implemented locally |
| Action-bound, expiring approvals | Implemented for mock actions |
| Integer budgets, reservations, period caps | Implemented for simulated spend |
| Project acceptance and approved room growth | Implemented using synthetic artifact hashes |
| Model profile selection with capability/data filtering | Universal Agent API registry (OpenAI, Anthropic, Gemini, OpenRouter, Groq, DeepSeek, Mistral, xAI, Together, keyless local Ollama/LM Studio/vLLM, custom HTTP agent, mock) + full role assignment matrix (`company`, `department`, `position`, `employee`, `task`) + routing simulator + full Settings & Config UI on both Desk and Companion; API keys stay strictly in host env vars (`credential_ref`) |
| Signal ingestion and impact briefs | Implemented; live RSS/Atom poll; HTTP list/create/correct; desk lists briefs (no auto-publish) |
| Hardware firmware skill gaps and learning | Implemented locally, including allowlisted HTTPS `POST /api/v1/learning/{id}/study-url` (fail-closed on disallowed hosts; fetched text is task data only) |
| Quality Control inspection before acceptance | Implemented locally; producer and CEO cannot inspect |
| Human Resources development and training | Implemented locally; catalog id `people` |
| Employee hire, training files, goals and trends | Implemented locally; overdue training blocks hired dispatch |
| Career ladders and promotions | Engineering L1–L3 seeded; artifact/QC/skill/review evidence evaluated; HR proposes and CEO decides |
| Divisions and industry packs | Four seeded templates; consultant/CEO/seated heads propose; CEO activation atomically creates organization, learning, and division floorplan state |
| CEO scorecard and objectives | Persisted task acceptance, QC, dispatch, reservation/ledger, billed-cost, and revenue rows only; CEO/admin manages objective lifecycle |
| Master Consultant | Heuristic scan, cooldown-gated `POST /api/v1/consultant/reviews/run`, durable CEO decisions, revision/work-order handoff, and baseline/after ops measurements |
| ChatDev, GitHub and market integration interfaces | GitHub live when App configured; signed webhooks when `GITHUB_WEBHOOK_SECRET` set; feed poll live for approved RSS/Atom URLs; allowlisted doc fetch via `POST /api/v1/learning/{id}/study-url`; ChatDev opt-in when `CHATDEV_HOME` set (`GET /api/v1/chatdev/status` incl. `worker_image_chatdev` with optional `deps_ready`; worker live when `chatdev: true`; control-plane needs `CHATDEV_ALLOW_CONTROL_PLANE=1`); opt-in worker Docker image may include uv-synced ChatDev deps when `CHATDEV_ENABLE=1` |
| 14 departments, roster, activation and role prompts | Persistent seats/assignments; dormant dispatch requires explicit project activation and per-department budgets; seated requesting heads create cross-department requests for delivering-head acceptance; desk + companion show honest seat/roster state and head inbox; grant/roster-checked assignment queues specialist work |
| CEO desk and headquarters projection | Interactive Isometric Campus + high-DPI 2D Tactical Blueprint + List world (`/static/hq/*`) projecting persisted floorplans, bespoke architectural SVG interiors for all 14+ room types, six validated layered character sprite sets (explicit neutral placeholder when unset), live SSE activity badges, cross-department arcs, Floorplan Architect mode, and Sprite Studio; enriched `room_detail` shows real department tasks, queue, staff, models, deliverables, simulated/reserved costs, and decisions; expansion ledger remains fallback/annex |
| Isolated subprocess workers with gateway allowlist | Implemented; fs-dev defaults to container when ready; workers remain `--network none` |
| Remote worker host registry | Implemented: CEO CRUD + heartbeat; explicit `worker_host_id` pull jobs; default mock-complete, with opt-in container execution through a host-token gateway relay; claims carry ChatDev egress mode/network (never hostnames), allowlist execution fails closed unless the agent is locally ready; default dispatch same-host |
| Guided Work & Operations | Project, role, request, evidence and budget choices use server catalogs and editable templates. Task IDs are generated on queueing. The service checks grants again on submission. |
| Boardroom | CEO-convened project discussions support two to four employees, four to eight turns and read-only observation. Each completed turn is persisted. Opening a transcript triggers no model calls. |
| Interactive HQ world art & sprites | Implemented across Desk (`/static/hq/*`) and Companion (`companion/src/world/*`) with architectural SVG room interiors and 6 validated sprite sets (photoreal raster packs optional/deferred) |
| fs-dev production hosting | systemd + Caddy + Docker workers; same-host `.101` worker plane (`worker_plane` on `/workers/status`) + optional API egress via policy routing |
| Mobile CEO companion PWA + dashboard APIs | Implemented; five-domain shell (Home · Work · People · Money · More) with persisted Home Needs-you queue, Interactive HQ World & Sprite Studio (`HqWorldView`), Finance refunds & provider invoice CSV import, org catalog/seats/roster, head inbox/assign, dormant-department activation, and explicit department budgets; LAN HTTPS and Tailscale access documented; Web Push live when VAPID keys configured; native Expo shell for iOS/Android Tailscale handoff |
| Desktop installers (macOS & Windows x64) | Implemented via `python -m packaging.build_installers` (`make installers`): self-contained CPython 3.12 + pre-installed wheels packaged as macOS `.dmg` & `.pkg` (`FS-Corporation.app`, standalone `API Manager.app` with distinct `API-Manager.icns`, `fs-corporation` & `fs-corporation-api-manager` CLIs) and Windows x64 NSIS `Setup.exe` & `Portable.zip` (with `API Manager` Start Menu/Desktop shortcuts using `API-Manager.ico` & `Launch-API-Manager.vbs`) with `SHA256SUMS.txt` |
| Live providers inside worker boundary | Model invoke when key set; GitHub when App installed; feed fetch for approved URLs; allowlisted doc fetch via `study-url`; ChatDev live in worker when `chatdev: true` + pin-verified home (default mock otherwise) |

## Documentation map

- [Project context and decisions](docs/00-project-context.md)
- [Product requirements and acceptance criteria](docs/01-product-requirements.md)
- [Architecture and trust boundaries](docs/02-architecture.md)
- [Domain model and event contracts](docs/03-data-model.md)
- [CEO governance and delegated authority](docs/04-governance.md)
- [Organization and department operations](docs/05-organization.md)
- [Models, tools and team composition](docs/06-model-routing.md)
- [Pinned ChatDev integration](docs/07-chatdev-integration.md)
- [GitHub forks and Cursor collaboration](docs/08-github-cursor.md)
- [Markets, trends and events](docs/09-market-intelligence.md)
- [Growth, construction and headquarters](docs/10-growth-and-building.md)
- [User experience specification](docs/11-user-experience.md)
- [Security and execution boundaries](docs/12-security.md)
- [Operations, budgets and recovery](docs/13-operations.md)
- [Milestones and implementation backlog](docs/14-roadmap.md)
- [Testing and definition of done](docs/15-testing.md)
- [API contract (loopback)](docs/16-api-contract.md)
- [Source references and upstream decisions](docs/17-sources.md)
- [Handoff and current limitations](docs/18-handoff.md)
- [Master Consultant and improvement proposals](docs/19-master-consultant.md)
- [Hardware projects and skill learning](docs/20-hardware-skills.md)
- [Quality Control and Human Resources](docs/21-quality-hr.md)
- [Employee development, training and performance](docs/22-employee-development.md)
- [Isolated workers and gateway](docs/23-isolated-workers.md)
- [Mobile CEO companion](docs/24-mobile-companion.md)
- [fs-dev deployment](docs/25-fs-dev-deployment.md)
- [Owner live-configuration checklist](docs/26-owner-live-configuration.md)
- [Local Docker development](deploy/dev/README.md)

This bundle contains original starter code, not a vendored ChatDev checkout. The upstream integration baseline is pinned in [upstream.lock.json](config/upstream.lock.json). Licensing and attribution details are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
