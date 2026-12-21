# Company growth and virtual construction

## Two distinct forms of progress

Visual progress celebrates accepted project milestones. Operational expansion adds positions, enabled tools, infrastructure or ongoing cost only when justified and approved. Keep simulated construction credits separate from real provider bills and real revenue.

Each unique accepted project may award one progress credit in the first release. Later use weighted milestones with an explicit anti-duplication policy. Reopening work or retrying an acceptance event cannot farm credits. If acceptance is withdrawn, record a compensating event; do not erase the historical decision.

## Growth proposal

Evidence of a bottleneck or missing capability; accepted milestone references; expected workload; alternatives such as shared staff; requested positions/rooms/tools; setup and ongoing real costs; simulated cost; success measures; approval scope; rollback/deactivation plan.

Company size is not itself a success measure. The company can expand visual space without activating expensive workers. A room can host several roles, and dormant staff retain knowledge without continuous inference.

## Facilities workflow

Facilities architect drafts a room plan. Finance estimates operating impact. CEO or authorized delegate approves the exact expansion. General contractor breaks it into provisioning tasks. Specialist contractors configure storage, workspace isolation, permitted tools and visual layout. An independent inspector verifies required capabilities and permission boundaries. Accepted inspection activates the room and emits room.built.

These are virtual/software contractors. A networking contractor configures an approved service boundary; an art contractor creates room assets; a workspace contractor provisions approved task storage. No physical building services are implied.

## Visual stages

1. Small office: executive desk and shared project workspace.
2. Dedicated studios: Engineering, Art and Marketing zones.
3. Operations floor: Finance, IT, Support and meeting rooms.
4. Specialized spaces: media studio, training center and research lab.
5. Additional wings/buildings: justified by the portfolio and capacity.

The chrome uses the cosmic-restraint system. Both the CEO desk (`/static/hq/*`) and the Mobile Companion (`companion/src/world/HqWorldView.tsx`) project persisted department floorplans in an interactive **Isometric Campus** (with architectural SVG interiors for all 14 core department room types plus industry-pack rooms, multi-cell depth sorting, zoom/pan/fit/expand camera controls, floor/division switcher, layer toggles, live SSE activity badges, and cross-department request arcs) alongside a high-DPI **2D Tactical Blueprint**, a keyboard-accessible **List** view, and warning chips for unmet room requirements. Persisted department staff render as layered validated SVG character sprites across six sprite sets (`default`, `executive`, `engineering`, `creative`, `quality`, `operations`), or as an explicit dashed neutral placeholder silhouette when no sprite is set; selecting any worker opens their persisted worker card and the HR/CEO **Sprite Studio**, and authorized operators can place, move, or remove rooms live via **Floorplan Architect** mode. When no floorplan rooms exist, the isometric expansion ledger remains the fallback (or renders alongside persisted floorplans as the expansion annex). All decorative motion respects `prefers-reduced-motion` and an explicit viewport toggle. Photoreal raster art packs remain optional/deferred.

## Projection rules

Room identity derives from floorplan room ID or expansion ID; room state derives from authoritative persisted tables and events. Replaying events must reconstruct the same operational building. Agent auras, ambient scan lines, and collaboration arcs are decorative projections of persisted state and must never pretend that a task is running or delay actual completion. If a task fails, show its actual failed/blocked state.

Clicking a room reveals its purpose, staff/model assignments, queue, tasks, deliverables, simulated and reserved costs, active sessions, and related decisions from persisted events (`source: "persisted_events"`). Show proposed rooms distinctly from active rooms. Offline/dormant activity is visible without implying live agents. Empty staff or deliverable lists stay empty.

## Current core

Floorplans, grid-positioned rooms, per-department minimum room requirements, six validated sprite catalogs (`config/sprite-sets.json`, exposed at `GET /api/v1/sprite-sets`), worker sprite selections, and editable identity fields persist in SQLite. CEO or authenticated admin-companion layout mutations fail closed on unknown room types, grid bounds, overlap, and removal of expansion-bound rooms. Sprite and identity mutations additionally require HR or CEO authority and reject values outside the seeded sprite catalog. A default plan places one room for every non-retired department; requirement gaps and missing sprites remain warnings/placeholders, never invented operational state.

The separate growth ledger remains: CEO acceptance of one synthetic draft per project creates one expansion proposal, and approved contractor work can build it. Floorplan layout does not imply staffing, running models, real resource provisioning, or real cost.
