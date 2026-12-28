# Custom Worker Blueprint Format (`.md` + Sprite Image)

FS-Corporation lets the owner or HR generate a fully developed custom worker from a documented Markdown blueprint file (`.md`) and an optional custom character sprite image (`PNG`, `WebP`, or `JPEG`).

This document defines **`format_version: 1`**, enforced identically across the CEO Desk UI, Mobile Companion PWA, REST API, and CLI.

> **Authority & Security Boundary:** All prose and bullet lists inside a worker blueprint (`background`, `viewpoint`, `responsibilities`, `operating_guidelines`, `decision_principles`, `tools`, `custom_attributes`) are stored as **advisory employee persona metadata**. Blueprint content never modifies company policy, never grants action or budget scopes, and never bypasses CEO approvals.

---

## 1. File Structure

A Custom Worker Blueprint is a UTF-8 Markdown file (max **128 KB**) containing:

1. **YAML Frontmatter** delimited by `---` lines at the top of the file (uses spaces, not tabs).
2. **Optional Markdown Body** with an optional `# Display Name` H1 heading and canonical `## Section` headings for long-form persona prose and lists.

Unknown frontmatter keys **fail closed** (validation rejects them so typos like `departmant:` are never silently ignored). Unknown `## Section` headings in the body emit a warning and are ignored.

---

## 2. Frontmatter Reference (`format_version: 1`)

| Field | Type | Required | Constraints / Notes |
| --- | --- | --- | --- |
| `format_version` | integer | Recommended (`1`) | Must be `1`. Unsupported versions fail closed. |
| `id` (or `employee_id`) | string | Optional | Unique lowercase slug (`^[a-z0-9][a-z0-9_-]{1,62}$`). Auto-generated from `department` + `display_name` if omitted. |
| `display_name` (or `name`) | string | **Required** | Employee full name (1–80 chars). May fall back to top-level `# Heading`. |
| `department` (or `department_id`) | string | **Required**\* | Existing non-retired department ID (e.g. `engineering`, `design`, `quality`, `operations`, `product`, `executive`). |
| `title` (or `role`) | string | **Required**\* | Role title (1–100 chars). Forms `position_id = "<department>:<title>"`; auto-created on the department if new. |
| `position_id` | string | Optional\* | Shorthand `"<department>:<title>"`. Must match `department` if both are set. |
| `assign_as_head` | boolean | Optional (`false`) | If `true`, appoints this worker as the Department Head of `department`. |
| `additional_positions` | list[string] | Optional | Up to 8 secondary roles (`"department:Title"` or `"Title"` in the same department). |
| `employee_type` | string | Optional (`ai`) | One of: `ai`, `human`. Marks real human team members with a distinct Human badge in Desk, 3D HQ, and Companion Phone. |
| `seniority` | string | Optional (`mid`) | One of: `junior`, `mid`, `senior`, `staff`, `principal`, `lead`, `executive`. |
| `career_level` | int \| string | Optional | Integer `level_index` (`1..N`), career level ID, or level title on the department career ladder. Defaults to level 1. |
| `headline` | string | Optional | Concise 1-line specialty (<= 160 chars). Defaults to `title`. |
| `background` | string | **Required**\*\* | Executive/professional bio (<= 2400 chars). May be written in `## Background` instead. |
| `viewpoint` | string | Optional | Guiding philosophy (<= 800 chars). Also supported in `## Viewpoint`. |
| `growth_focus` | string | Optional | Next development priority (<= 240 chars). Also supported in `## Growth Focus`. |
| `communication_style` | string | Optional | How the worker communicates in chat & Boardroom (<= 120 chars). |
| `work_style` | string | Optional | How the worker approaches execution (<= 120 chars). |
| `model_profile` | string | Optional | Existing configured model profile ID to pin directly to this employee (requires `model.assign` scope). |
| `personality_traits` | list[string] | Optional | Up to 10 traits (<= 60 chars each). Merges with `## Personality Traits`. |
| `skills` | list[string] | Optional | Up to 16 skills (<= 60 chars each). Merges with `## Skills`. |
| `strengths` | list[string] | Optional | Up to 12 strengths (<= 80 chars each). Auto-derived from traits + skills if omitted. |
| `responsibilities` | list[string] | Optional | Up to 12 role responsibilities (<= 240 chars each). Merges with `## Responsibilities`. |
| `operating_guidelines` | list[string] | Optional | Up to 12 advisory working instructions (<= 240 chars each). Merges with `## Operating Guidelines`. |
| `decision_principles` | list[string] | Optional | Up to 10 decision heuristics (<= 240 chars each). Merges with `## Decision Principles`. |
| `tools` | list[string] | Optional | Up to 16 advisory tool/capability labels (<= 60 chars each). |
| `tags` | list[string] | Optional | Up to 12 metadata tags (<= 40 chars each). |
| `sprite` | mapping | Optional | Layered fallback sprite config (`sprite_set`, `body`, `palette`, `accessories`, `image`). See Section 4. |
| `voice` | mapping | Optional | Per-employee voice casting hints (`register`, `pitch`, `rate`, `voice_hint`). See Section 5. |
| `goals` | list[object] | Optional | Up to 6 initial performance goals (`title`, `target` non-negative int, `period`). |
| `custom_attributes` | mapping | Optional | Up to 20 flat scalar (`string` / `number` / `boolean` / `null`) metadata fields (key regex `^[A-Za-z0-9_.-]{1,48}$`). |

\* Supply `department` + `title`, or `position_id` (`department:Title`).
\*\* Supply `background` in frontmatter or under `## Background`.

---

## 3. Supported Markdown Body Sections

You can place long-form text or bullet lists in the Markdown body below the closing `---`. For list fields, frontmatter items and Markdown bullets are deduplicated and merged.

| Canonical Heading | Accepted Aliases | Format |
| --- | --- | --- |
| `## Background` | `## Bio`, `## About` | Prose paragraph(s) |
| `## Headline` | — | Single-line summary |
| `## Viewpoint` | `## Philosophy` | Prose paragraph(s) |
| `## Growth Focus` | `## Growth` | Prose or single line |
| `## Communication Style` | — | Short phrase |
| `## Work Style` | — | Short phrase |
| `## Responsibilities` | — | Bulleted (`- `) or numbered list |
| `## Operating Guidelines` | `## Instructions`, `## Working Guidelines`, `## Guidelines` | Bulleted or numbered list |
| `## Decision Principles` | `## Principles` | Bulleted or numbered list |
| `## Personality Traits` | `## Personality`, `## Traits` | Bulleted or comma-separated list |
| `## Skills` | — | Bulleted or comma-separated list |
| `## Strengths` | — | Bulleted or comma-separated list |
| `## Tools` | — | Bulleted or comma-separated list |
| `## Tags` | — | Bulleted or comma-separated list |
| `## Goals` | `## Initial Goals`, `## Performance Goals` | Bullets: `- Ship baseline \| target: 3 \| period: Q1 2027` |

---

## 4. Sprite Image & Layered Fallback Specification

### Custom Sprite Image (Uploaded Alongside `.md`)

| Constraint | Value |
| --- | --- |
| **Accepted formats** | **PNG** (`image/png`), **WebP** (`image/webp`), **JPEG** (`image/jpeg`) — verified strictly by binary magic bytes |
| **Rejected formats** | SVG, HTML, XML, GIF, and arbitrary binary/text files (rejected to prevent stored XSS) |
| **Max file size** | **2 MB** (`2,097,152` bytes) |
| **Dimensions** | Minimum **16 × 16 px**, maximum **2048 × 2048 px** |
| **Recommended** | Square transparent **PNG** or **WebP** (`256 × 256` or `512 × 512 px`) with the character centered |
| **Persistence** | Stored transactionally in SQLite (`worker_sprite_images`, Alembic `0032`) with SHA-256 digest and included in `backup` / `restore` |

Where the uploaded custom sprite renders:
- **3D Isometric HQ Campus:** Depth-sorted 2.5D upright character standee seated/standing inside the employee's department room.
- **2D SVG Floorplan & Portraits:** Framed crisp avatar with activity aura and nameplate across People, Today, and Room cards.
- **Mobile Companion PWA:** Authenticated blob-cached avatar across People, Person detail, and HQ views.
- **Sprite Studio:** Replace or remove the custom image at any time on any employee; removing it falls back cleanly to the worker's layered SVG/3D sprite.

### Layered Fallback `sprite:` Block

Even when uploading a custom sprite image, you may include a `sprite:` block matching [config/sprite-sets.json](../config/sprite-sets.json) as a layered fallback (defaults are chosen automatically by department if omitted):

```yaml
sprite:
  sprite_set: engineering   # default | executive | engineering | creative | quality | operations
  body: hoodie              # valid body for sprite_set (e.g. round, square, tailored, hoodie, labcoat, smock, varsity)
  palette: cosmic           # valid palette for sprite_set (aurora, cosmic, ultraviolet, neutral, amber, crimson, lagoon, orchid, copper)
  accessories:
    eyewear: glasses        # glasses | visor | monocle | safety-goggles
    headwear: headset       # headset | cap | beanie | beret | hardhat | fedora
    badge: architect        # executive | qc-shield | hr-star | architect | lead | spark
  image: maya-lin-sprite.png
```

---

## 5. Voice Casting (`voice:` Block)

Optional voice parameters guide per-employee SpeechSynthesis casting in the Boardroom and direct 3D employee voice chat:

```yaml
voice:
  register: female          # female | male | neutral
  pitch: 1.04               # 0.80 .. 1.24
  rate: 1.01                # 0.85 .. 1.25
  voice_hint: Samantha      # optional preferred OS voice name substring
```

---

## 6. How to Create, Export, and Update Custom Workers

### CEO Desk UI
1. Open **People → Hire**.
2. Click **Download `.md` template** or **Create from `.md` + sprite**.
3. Upload or paste your `.md` file and optionally pick a PNG/WebP/JPEG sprite image.
4. Click **Validate & preview** to inspect resolved department, career level, sprite metadata, warnings, and any errors before creating.
5. Click **Create & hire worker** — the worker is created atomically, placed in their department room, and opened on their profile page.
6. On any employee's profile page, click **Download `.md`** to export a round-trippable blueprint, or **Change how they look** to upload/replace/remove their custom sprite image in Sprite Studio.

### Mobile Companion PWA
- Open **People → Hire → Create from `.md` + sprite** to pick a `.md` file + sprite image, validate, and hire directly from your phone.

### CLI
```bash
# Write starter template
python3 -m company worker-template --out my-worker.md

# Import a custom worker (.md + optional sprite image)
python3 -m company import-worker --db .local/company.db --markdown my-worker.md --sprite my-worker.png

# Export any existing employee to .md
python3 -m company export-worker --db .local/company.db --employee eng-maya-lin --out eng-maya-lin.md
```

### REST API
- `GET /api/v1/workers/blueprint/template` (`?raw=1` for raw Markdown download)
- `POST /api/v1/workers/blueprint/preview` (read-only schema & DB validation)
- `POST /api/v1/workers/custom` (idempotent `Command` envelope creating worker + sprite atomically; requires `organization.write`, plus `model.assign` if `model_profile` is set)
- `GET /api/v1/workers/{employee_id}/blueprint.md` (export worker as `format_version: 1` Markdown)
- `GET /api/v1/workers/{employee_id}/sprite-image` (authenticated image stream with `ETag`, `nosniff`, and `CSP: default-src 'none'`)
- `POST /api/v1/workers/{employee_id}/sprite-image` (upload or replace custom sprite image)
- `DELETE /api/v1/workers/{employee_id}/sprite-image` (remove custom sprite image and revert to layered sprite)

---

## 7. Complete Starter Example

See [examples/custom-worker-template.md](../examples/custom-worker-template.md) for a ready-to-edit blueprint containing every supported attribute.
