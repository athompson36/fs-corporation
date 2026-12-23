/* Universal Field Hover Info Popups (Description + Clickable Examples).
 * Automatically attaches an accessible `?` badge and non-blocking floating popover
 * to text inputs & textareas across the CEO Desk (including dynamic wizards/drawers).
 */
(function (global) {
  'use strict';

  const FIELD_HELP_CATALOG = {
    // Project Wizard & Project Enrollment
    'wiz-title': {
      title: 'Project Name',
      badge: 'TITLE',
      desc: 'Human-friendly project name shown across the CEO Desk, Boardroom, and Scorecard. Automatically generates a clean lowercase Project ID slug.',
      examples: ['Telemetry Hub v2', 'Customer Billing Portal', 'ESP32 Environment Sensor'],
    },
    'wiz-project-id': {
      title: 'Project ID',
      badge: 'SLUG',
      desc: 'Unique lowercase identifier used in URLs, Git branch namespaces, budgets, and audit logs. Use letters, numbers, and hyphens only.',
      examples: ['telemetry-hub-v2', 'customer-billing-portal', 'esp32-env-sensor'],
    },
    'wiz-brief': {
      title: 'Project Brief',
      badge: 'SCOPE',
      desc: 'Concise summary of project goals, target users, constraints, and key deliverables shared with every assigned department head.',
      examples: [
        'Build a real-time telemetry ingestion API and dashboard with fail-closed budget enforcement and automated QC verification.',
        'Deliver a responsive customer onboarding portal with role-based permissions, audit trail, and end-to-end tests.',
      ],
    },
    'wiz-criteria': {
      title: 'Project Acceptance Criteria',
      badge: 'QC GATE',
      desc: 'Verifiable checks Quality Control must confirm before any deliverable or revision can be accepted and merged.',
      examples: [
        'All unit tests pass with zero regressions, API responses match schema, and UI has 0px overflow on desktop & mobile.',
        'Code diff passes independent QC review, security boundaries stay fail-closed, and verification evidence is attached.',
      ],
    },
    'enroll-project-id': {
      title: 'Project ID',
      badge: 'SLUG',
      desc: 'Unique lowercase project identifier used in audit events, budgets, and repository work assignments.',
      examples: ['robotics-controller', 'mobile-companion-v2', 'analytics-pipeline'],
    },
    'enroll-project-brief': {
      title: 'Project Brief',
      badge: 'SCOPE',
      desc: 'Clear statement of objectives, scope boundaries, and expected deliverables so departments and QC share one source of truth.',
      examples: [
        'Design and build an offline-first telemetry service with strict scope checks and unit/E2E verification.',
        'Create an ESP32 sensor controller with certified hardware skill gates and reproducible test fixtures.',
      ],
    },
    // Dispatches & Cross-Department Requests
    'dispatch-brief': {
      title: 'Dispatch Brief',
      badge: 'WORK ORDER',
      desc: 'Actionable instructions sent to selected department heads along with their allocated integer-cent budgets.',
      examples: [
        'Implement the new REST endpoints, add failure-mode unit tests, and prepare a concise completion summary for QC.',
        'Produce visual design tokens and responsive layouts for the new dashboard cards.',
      ],
    },
    'dispatch-criteria': {
      title: 'Acceptance Criteria',
      badge: 'VERIFICATION',
      desc: 'Objective pass/fail conditions that independent Quality Control will verify against the produced artifact.',
      examples: [
        'All automated tests pass; no secrets exposed in logs or browser state; documented API contract updated.',
        'Accessibility keyboard navigation verified and zero console errors in headless Chromium E2E.',
      ],
    },
    'xd-subject': {
      title: 'Request Subject',
      badge: 'HANDOFF',
      desc: 'Short headline naming the concrete deliverable one department needs from another.',
      examples: ['API contract review for telemetry export', 'Icon & badge artwork for Office Metrics', 'Security audit of OAuth session cookie'],
    },
    'xd-brief': {
      title: 'Cross-Department Brief',
      badge: 'HANDOFF',
      desc: 'Context, inputs, and handoff details the delivering department needs to complete this governed inter-department request.',
      examples: [
        'Engineering needs SVG/PNG icons at 32px and 192px matching the Cosmic-Glass palette before Friday release.',
        'Please audit the new project wizard launch endpoint for fail-closed scope checks and idempotency replay safety.',
      ],
    },
    'xd-accept': {
      title: 'Handoff Acceptance Criteria',
      badge: 'QC GATE',
      desc: 'Exact criteria the requesting department and QC will use to accept this cross-department deliverable.',
      examples: [
        'Deliverable matches design tokens, passes automated checks, and links exact artifact hash.',
        'Zero high/critical security findings and full regression test coverage included.',
      ],
    },
    'xd-budget-owner': {
      title: 'Budget Owner',
      badge: 'ACCOUNTING',
      desc: 'Principal or department accountable for approving spend against this cross-department request.',
      examples: ['owner', 'engineering', 'finance'],
    },
    'xd-escalation': {
      title: 'Escalation Path',
      badge: 'GOVERNANCE',
      desc: 'Who gets notified if this handoff slips past its due date or becomes blocked.',
      examples: ['owner', 'executive', 'seat:executive'],
    },
    // Repository Work
    'rw-brief': {
      title: 'Repository Assignment Brief',
      badge: 'PRIVATE GIT',
      desc: 'Describes the exact change or proposal the department should draft inside its isolated private repository.',
      examples: [
        'Draft a minimal fix for the retry backoff bug with targeted unit tests — do not alter unrelated modules.',
        'Create an architectural proposal comparing caching options with clear rollback steps.',
      ],
    },
    'rw-criteria': {
      title: 'Repository Acceptance Criteria',
      badge: 'REVIEW GATE',
      desc: 'Conditions Quality Control checks on the exact Git diff before your separate owner approval permits merge to main.',
      examples: [
        'Diff touches only scoped files, preserves fail-closed checks, and includes deterministic failure tests.',
        'Proposal cites exact file paths, tradeoffs, and verification commands without unverified claims.',
      ],
    },
    'rw-path': {
      title: 'New File Path',
      badge: 'REPO PATH',
      desc: 'Relative repository path inside the isolated checkout (no leading slash or parent-directory traversal).',
      examples: ['src/telemetry/metrics.py', 'docs/proposals/caching-plan.md', 'tests/test_retry_backoff.py'],
    },
    'rw-instructions': {
      title: 'Instructions for Department Head',
      badge: 'AI DRAFT',
      desc: 'Targeted guidance sent alongside the brief and selected file when requesting a private AI draft revision.',
      examples: [
        'Keep changes under 80 lines, preserve backward compatibility, and add docstrings for public helpers.',
        'Address the QC findings from the previous review and avoid adding external dependencies.',
      ],
    },
    // Custom Department Builder
    'desk-dept-id': {
      title: 'Department ID',
      badge: 'SLUG',
      desc: 'Unique lowercase department slug used in seat IDs (seat:<id>), positions, routing scopes, and floorplan rooms.',
      examples: ['ai-research', 'robotics-lab', 'customer-advocacy'],
    },
    'desk-dept-name': {
      title: 'Department Name',
      badge: 'IDENTITY',
      desc: 'Display name shown on 3D HQ room signs, Org Roster, Recruiting Office, and Office Metrics.',
      examples: ['AI Research Lab', 'Hardware Prototyping', 'Developer Relations'],
    },
    'desk-dept-head': {
      title: 'Department Head Title',
      badge: 'SEAT TITLE',
      desc: 'Leadership title for this department’s primary seat (1 seated head enables the department to operate).',
      examples: ['Chief Research Officer', 'VP of Robotics', 'Head of Developer Relations'],
    },
    'desk-dept-mission': {
      title: 'Department Mission',
      badge: 'CHARTER',
      desc: 'Core mandate explaining what value this department owns inside the company.',
      examples: [
        'Evaluate new AI models on reproducible offline benchmarks and optimize token cost/quality ratios.',
        'Build, test, and document embedded hardware prototypes under strict skill certification gates.',
      ],
    },
    'desk-dept-context': {
      title: 'Custom Department Context & Charter',
      badge: 'SCOPED DATA',
      desc: 'Rich operating context injected as scoped task data into Boardroom, Recruiting, and Drafting prompts (root owner policy always takes precedence).',
      examples: [
        'Operate as an empirical research unit: cite model IDs, token counts, and reproducible test fixtures in every brief; never modify production branches directly.',
        'Prioritize concise, jargon-free customer guides and verified reproduction steps for every support escalation.',
      ],
    },
    'desk-dept-rules': {
      title: 'Department Operating Rules',
      badge: '1 PER LINE',
      desc: 'Specific guardrails and review standards for this department (strictly subordinate to company root policy and QC gates).',
      examples: [
        'Cite exact file paths and test commands in every proposal\nNever bypass independent QC approval\nFlag unverified external claims clearly',
        'Keep model token usage under $2 per exploratory run\nEscalate cross-team blockers within 24 hours',
      ],
    },
    'desk-dept-goals': {
      title: 'Department Goals & KPIs',
      badge: '1 PER LINE',
      desc: 'Measurable objectives displayed on the department card and tracked alongside Office Metrics.',
      examples: [
        'Publish 2 verified model cost/quality reports per month\nMaintain >=95% reproducible fixture pass rate',
        'Achieve >=90% first-pass QC acceptance rate\nZero overdue cross-department handoffs',
      ],
    },
    'desk-dept-positions': {
      title: 'Starter Positions',
      badge: 'COMMA LIST',
      desc: 'Optional comma-separated role titles automatically created under this department so you can recruit into them immediately.',
      examples: ['Principal Researcher, Evaluation Engineer, Benchmark Analyst', 'Firmware Engineer, Hardware QA Specialist'],
    },
    'desk-dept-room': {
      title: '3D HQ Room Style',
      badge: 'INTERIOR',
      desc: 'Selects the architectural 3D furniture & desk layout used for this department’s room in the 4×4 hallway campus.',
      examples: ['research', 'engineering', 'hardware', 'boardroom', 'art', 'finance'],
    },
    // Recruiting & Staff
    'recruiting-focus': {
      title: 'Desired Traits & Focus',
      badge: 'OPTIONAL',
      desc: 'Optional hints guiding the AI Recruiting Office when synthesizing new job candidates for open roles.',
      examples: [
        'systems thinker, calm under pressure, Python & distributed reliability',
        'playful visual designer, Cosmic-Glass UI craft, strong accessibility instinct',
        'detail-obsessed QA auditor, security-first mindset',
      ],
    },
    'rec-edit-name': {
      title: 'Candidate Display Name',
      badge: 'PROFILE',
      desc: 'Full display name shown on 3D HQ nameplates, Boardroom transcripts, and Office Metrics.',
      examples: ['Elena Rostova', 'Dr. Aris Chen', 'Sora Takahashi'],
    },
    'rec-edit-headline': {
      title: 'Role Specialty / Headline',
      badge: 'SUMMARY',
      desc: 'One-line summary of this candidate’s domain specialty shown on their worker card.',
      examples: ['Principal Distributed Systems & API Architect', 'Lead Cosmic-Glass 3D & UI Designer'],
    },
    'rec-edit-comm': {
      title: 'Communication Style',
      badge: 'PERSONA',
      desc: 'Shapes how this employee speaks in Boardroom discussions and Direct 3D Employee Chat.',
      examples: ['Direct, crisp & evidence-driven', 'Collaborative, visual & structured', 'Skeptical, thorough & polite'],
    },
    'rec-edit-traits': {
      title: 'Personality Traits',
      badge: 'COMMA LIST',
      desc: 'Comma-separated character traits that distinguish this employee’s voice and perspective.',
      examples: ['analytical, pragmatic, collaborative, resilient', 'creative, empathetic, detail-oriented, calm'],
    },
    'rec-edit-skills': {
      title: 'Skills & Specialties',
      badge: 'COMMA LIST',
      desc: 'Comma-separated technical or operational skills tracked on the employee’s profile.',
      examples: ['Python, FastAPI, SQLite, Security Audits, Testing', '3D Canvas, SVG Illustration, Design Systems, Mobile UX'],
    },
    'rec-edit-work': {
      title: 'Work Style',
      badge: 'CADENCE',
      desc: 'How this employee approaches planning, execution, and handoffs.',
      examples: ['High-ownership builder who writes tests first', 'Structured coordinator who surfaces risks early'],
    },
    'hire-emp-id': {
      title: 'Employee ID',
      badge: 'SLUG',
      desc: 'Unique lowercase identifier for manually hiring an employee.',
      examples: ['dev-aria', 'qc-liam', 'research-aris'],
    },
    'hire-emp-name': {
      title: 'Employee Display Name',
      badge: 'IDENTITY',
      desc: 'Name displayed on their 3D campus nameplate and activity logs.',
      examples: ['Aria Chen', 'Liam Vance', 'Maya Kapoor'],
    },
    'hire-emp-pos': {
      title: 'Position ID',
      badge: 'ROLE',
      desc: 'Format `<department_id>:<Role Title>` matching an active position in Organization.',
      examples: ['engineering:Developer', 'quality:QC Inspector', 'product:Product Manager'],
    },
    'hire-emp-bg': {
      title: 'Employee Background',
      badge: 'BIO',
      desc: 'Brief summary of prior experience and domain strengths.',
      examples: ['10 years building resilient Python APIs and automated verification pipelines.'],
    },
    // Objectives, Boardroom, Governance, Architect, Settings
    'objective-title': {
      title: 'Objective Title',
      badge: 'SCORECARD',
      desc: 'Executive milestone tracked on the CEO Scorecard against confirmed operational results.',
      examples: ['Ship v1.0 Telemetry Service with 95% QC pass rate', 'Zero overdue dispatches for Q1'],
    },
    'objective-target': {
      title: 'Objective Target JSON',
      badge: 'MEASURED KPI',
      desc: 'Optional JSON thresholds evaluated strictly against confirmed scorecard events (leave blank for qualitative tracking).',
      examples: [
        '{"accepted_artifacts": 5}',
        '{"qc_pass_rate": 0.95, "overdue_dispatches": 0}',
        '{"revenue_cents": 250000}',
      ],
    },
    'meeting-topic': {
      title: 'Brainstorming Agenda / Idea Prompt',
      badge: 'BRAINSTORM',
      desc: 'Describe a new product idea, repository plan, or delivery question (up to 300 chars) to discuss with any selected employees — no existing project required.',
      examples: [
        'Brainstorm our next telemetry SaaS product: architecture, milestones, dependencies, and realistic department budgets.',
        'Review our attached repo dependencies and propose an engineering + QC roadmap we can approve in one click.',
      ],
    },
    'meeting-ceo-input': {
      title: 'CEO Live Brainstorming Prompt',
      badge: 'INTERACTIVE',
      desc: 'Jump into the live brainstorming session at any time to steer the conversation, ask follow-ups, or refine scope before synthesizing the kickoff plan.',
      examples: [
        'Let’s keep the v1 scope focused on read-only repo inspection and keep total budget under $10.',
        'Engineering and QC: what concrete dependencies must be satisfied before we start sprint 1?',
      ],
    },
    'rb-local-path-input': {
      title: 'Local Folder Path',
      badge: 'LOCAL DRIVE',
      desc: 'Absolute path to any Git or non-Git project folder on your machine (native desktop mode only). Click Inspect to preview stack & dependencies.',
      examples: [
        '~/Documents/my-project',
        '/Users/andrew/Documents/fs-tech/fs-corporation',
      ],
    },
    'rb-gh-search': {
      title: 'Filter GitHub Repositories',
      badge: 'GITHUB PAT',
      desc: 'Filter your private and public GitHub repositories fetched read-only via GITHUB_TOKEN in API Manager (no GitHub App needed).',
      examples: ['fs-corporation', 'api', 'private'],
    },
    'hq-arch-label': {
      title: 'Room Display Label',
      badge: '3D SIGN',
      desc: 'Label displayed on the 3D Campus floorplan and minimap for this room.',
      examples: ['Engineering Studio', 'AI Research Lab', 'Hardware Prototyping Bench'],
    },
    'agent-profile-model': {
      title: 'Provider Model ID',
      badge: 'MODEL ID',
      desc: 'Exact model identifier exposed by your connected provider API (use "Discover live models" to populate verified IDs).',
      examples: ['gemini-3.8-flash', 'claude-sonnet-4-6', 'gpt-4o'],
    },
    'desk-reorder-items': {
      title: 'Department Order JSON',
      badge: 'JSON ARRAY',
      desc: 'JSON array of `{id, display_order}` objects controlling display order across Organization and floorplan generation.',
      examples: ['[{"id":"executive","display_order":0},{"id":"engineering","display_order":1}]'],
    },
  };

  let popEl = null;
  let activeField = null;
  let hideTimer = null;

  function ensurePopover() {
    if (popEl) return popEl;
    popEl = document.createElement('div');
    popEl.id = 'fs-field-help-popover';
    popEl.className = 'fs-help-popover';
    popEl.setAttribute('role', 'tooltip');
    popEl.hidden = true;
    popEl.addEventListener('mouseenter', () => {
      if (hideTimer) { clearTimeout(hideTimer); hideTimer = null; }
    });
    popEl.addEventListener('mouseleave', () => scheduleHide());
    document.body.appendChild(popEl);
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && popEl && !popEl.hidden) hideNow();
    });
    document.addEventListener('click', (e) => {
      if (!popEl || popEl.hidden) return;
      if (popEl.contains(e.target)) return;
      if (activeField && (e.target === activeField || e.target.closest?.('.fs-help-trigger'))) return;
      hideNow();
    });
    return popEl;
  }

  function resolveMeta(field) {
    if (!field) return null;
    if (field.dataset.helpDesc || field.dataset.helpExamples) {
      let ex = [];
      try {
        ex = field.dataset.helpExamples ? JSON.parse(field.dataset.helpExamples) : [];
      } catch (_) {
        ex = String(field.dataset.helpExamples || '').split('|').map(s => s.trim()).filter(Boolean);
      }
      return {
        title: field.dataset.helpTitle || field.getAttribute('aria-label') || 'Field info',
        badge: field.dataset.helpBadge || 'HELP',
        desc: field.dataset.helpDesc || '',
        examples: ex,
      };
    }
    if (field.id && FIELD_HELP_CATALOG[field.id]) return FIELD_HELP_CATALOG[field.id];
    const key = field.dataset.helpKey;
    if (key && FIELD_HELP_CATALOG[key]) return FIELD_HELP_CATALOG[key];
    return null;
  }

  function positionPopover(anchor) {
    if (!popEl || !anchor) return;
    const rect = anchor.getBoundingClientRect();
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const width = Math.min(340, vw - 24);
    popEl.style.width = width + 'px';
    popEl.style.left = '0px';
    popEl.style.top = '0px';
    popEl.hidden = false;
    const popRect = popEl.getBoundingClientRect();

    let left = rect.left;
    if (left + width > vw - 12) left = Math.max(12, vw - width - 12);
    if (left < 12) left = 12;

    let top = rect.bottom + 8;
    if (top + popRect.height > vh - 12) {
      top = rect.top - popRect.height - 8;
    }
    if (top < 12) top = 12;

    popEl.style.left = Math.round(left) + 'px';
    popEl.style.top = Math.round(top) + 'px';
  }

  function showFor(field, anchor) {
    const meta = resolveMeta(field);
    if (!meta) return;
    if (hideTimer) { clearTimeout(hideTimer); hideTimer = null; }
    const pop = ensurePopover();
    activeField = field;
    field.setAttribute('aria-describedby', 'fs-field-help-popover');

    pop.replaceChildren();
    const head = document.createElement('div');
    head.className = 'fs-help-head';
    const title = document.createElement('strong');
    title.textContent = meta.title;
    const badge = document.createElement('span');
    badge.className = 'fs-help-badge';
    badge.textContent = meta.badge || 'INFO';
    head.append(title, badge);
    pop.appendChild(head);

    if (meta.desc) {
      const p = document.createElement('p');
      p.className = 'fs-help-desc';
      p.textContent = meta.desc;
      pop.appendChild(p);
    }

    if (Array.isArray(meta.examples) && meta.examples.length) {
      const exLabel = document.createElement('div');
      exLabel.className = 'fs-help-ex-label';
      exLabel.textContent = 'Examples (click to fill)';
      pop.appendChild(exLabel);
      const list = document.createElement('div');
      list.className = 'fs-help-ex-list';
      meta.examples.slice(0, 3).forEach((sample) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'fs-help-ex-chip';
        btn.textContent = sample;
        btn.addEventListener('click', (ev) => {
          ev.preventDefault();
          ev.stopPropagation();
          if (field && !field.disabled && !field.readOnly) {
            field.value = sample;
            field.dispatchEvent(new Event('input', { bubbles: true }));
            field.dispatchEvent(new Event('change', { bubbles: true }));
            field.focus();
          }
          hideNow();
        });
        list.appendChild(btn);
      });
      pop.appendChild(list);
    }

    positionPopover(anchor || field);
  }

  function scheduleHide() {
    if (hideTimer) clearTimeout(hideTimer);
    hideTimer = setTimeout(hideNow, 180);
  }

  function hideNow() {
    if (hideTimer) { clearTimeout(hideTimer); hideTimer = null; }
    if (activeField) {
      activeField.removeAttribute('aria-describedby');
      activeField = null;
    }
    if (popEl) popEl.hidden = true;
  }

  function findLabelFor(field) {
    if (field.id) {
      const explicit = document.querySelector(`label[for="${CSS.escape(field.id)}"]`);
      if (explicit) return explicit;
    }
    const parent = field.closest('label');
    return parent || null;
  }

  function bindField(field) {
    if (!field || field.dataset.fsHelpBound === '1') return;
    if (field.type === 'hidden' || field.type === 'checkbox' || field.type === 'radio') return;
    const meta = resolveMeta(field);
    if (!meta) return;
    field.dataset.fsHelpBound = '1';

    field.addEventListener('mouseenter', () => showFor(field, field));
    field.addEventListener('mouseleave', () => scheduleHide());
    field.addEventListener('focus', () => showFor(field, field));
    field.addEventListener('blur', () => scheduleHide());

    const label = findLabelFor(field);
    if (label && !label.querySelector('.fs-help-trigger')) {
      const trigger = document.createElement('button');
      trigger.type = 'button';
      trigger.className = 'fs-help-trigger';
      trigger.textContent = '?';
      trigger.setAttribute('aria-label', `Info and examples for ${meta.title}`);
      trigger.addEventListener('mouseenter', () => showFor(field, trigger));
      trigger.addEventListener('mouseleave', () => scheduleHide());
      trigger.addEventListener('click', (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        if (popEl && !popEl.hidden && activeField === field) {
          hideNow();
        } else {
          showFor(field, trigger);
        }
      });
      if (label.contains(field)) {
        field.before(trigger);
      } else {
        label.appendChild(trigger);
      }
    }
  }

  function scan(rootNode) {
    const scope = rootNode || document;
    scope.querySelectorAll('input, textarea').forEach(bindField);
  }

  function register(id, meta) {
    FIELD_HELP_CATALOG[id] = meta;
    const node = document.getElementById(id);
    if (node) bindField(node);
  }

  function init() {
    scan(document);
    if (global.MutationObserver && document.body) {
      const obs = new MutationObserver((mutations) => {
        for (const m of mutations) {
          for (const node of m.addedNodes) {
            if (node.nodeType === 1) {
              if (node.matches && node.matches('input, textarea')) bindField(node);
              if (node.querySelectorAll) node.querySelectorAll('input, textarea').forEach(bindField);
            }
          }
        }
      });
      obs.observe(document.body, { childList: true, subtree: true });
    }
  }

  global.FSFieldHelp = { init, scan, register, showFor, hideNow, catalog: FIELD_HELP_CATALOG };
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})(window);
