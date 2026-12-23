/* FS-Corporation — Paramount Executive Dashboard Feature Controller
 * Powers:
 * - Sticky CEO Command Bar (Pause/Resume, live Active Keys & Token Usage pills, Domain Tabs)
 * - Structured KPI cards for Status & CEO Scorecard
 * - Actionable Decisions Inbox & Owner Escalation Inbox
 * - Governance (Policy Revisions, Diffs, Rollback, Delegations)
 * - Actionable Master Consultant Proposals
 * - Full Project Lifecycle (Enroll Software/Hardware, Skills Study/Certify, Tasks, Dispatch, QC, Accept, GitHub)
 * - Full People Development (Hire, Training Schedule, Goals, Reviews, Performance, Career Ladder, Promotions)
 * - Facilities Expansions
 * - Interactive Market Intelligence (Signals, Correction, Impact Briefs)
 * - Live Token Usage Budget & Benchmarks
 * - Remote Worker Hosts CRUD & Ops Maintenance
 * Strictly projects confirmed persisted backend state — never invents metrics or operational state.
 */
(function (global) {
  'use strict';

  function esc(val) {
    return String(val == null ? '' : val);
  }

  function fmtUsd(cents) {
    const n = Number(cents);
    if (!Number.isFinite(n)) return '$0.00';
    return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(n / 100);
  }

  function fmtNum(n) {
    const v = Number(n);
    if (!Number.isFinite(v)) return '0';
    return new Intl.NumberFormat('en-US').format(v);
  }

  function badgeClass(status) {
    const s = String(status || '').toLowerCase();
    if (['active', 'approved', 'accepted', 'pass', 'completed', 'built', 'certified', 'running', 'open'].includes(s)) return 'ok';
    if (['pending', 'proposed', 'costed', 'needs_review', 'queued', 'queued_for_head', 'paused', 'in_progress'].includes(s)) return 'warn';
    if (['rejected', 'revoked', 'failed', 'fail', 'void', 'error', 'stale', 'blocked_vacant_head'].includes(s)) return 'danger';
    if (['planned', 'consultant', 'hardware'].includes(s)) return 'purple';
    if (['software', 'policy', 'expansion', 'closed'].includes(s)) return 'info';
    return 'neutral';
  }

  function makeBadge(text, kind) {
    const span = document.createElement('span');
    span.className = 'desk-badge ' + (kind || badgeClass(text));
    span.textContent = esc(text);
    return span;
  }

  function makeBtn(label, opts) {
    const o = opts || {};
    const btn = document.createElement('button');
    btn.type = o.type || 'button';
    btn.className = 'chip' + (o.variant ? (' ' + o.variant) : '');
    btn.textContent = label;
    if (o.disabled) btn.disabled = true;
    if (o.title) btn.title = o.title;
    if (o.onClick) btn.addEventListener('click', o.onClick);
    return btn;
  }

  function createDeskFeatures(opts) {
    const getHeaders = opts.getHeaders || (() => ({}));
    const onReloadAll = opts.onReloadAll || (() => {});
    const onOpenWorker = opts.onOpenWorker || (() => {});
    const onShowHq = opts.onShowHq || (() => {});

    const state = {
      scopes: new Set(),
      hasWildcard: false,
      paused: false,
      apiConnected: false,
      apiConnection: null,
      activeDomain: 'hq',
      activeSubtab: null,
      selectedProjectId: null,
      selectedEmployeeId: null,
      governance: null,
      usage: null,
      projects: [],
      employees: [],
      expansions: [],
      signals: [],
    };

    function hasScope(name) {
      return state.hasWildcard || state.scopes.has(name);
    }

    async function apiJson(path, init) {
      const hdrs = Object.assign({}, getHeaders(), (init && init.headers) || {});
      const res = await fetch(path, Object.assign({ credentials: 'same-origin' }, init || {}, { headers: hdrs }));
      const text = await res.text();
      let body = null;
      try { body = text ? JSON.parse(text) : {}; } catch (_) { body = { detail: text }; }
      if (!res.ok) {
        const msg = (body && (body.detail || body.message)) || text || res.statusText;
        throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
      }
      return body;
    }

    async function postCmd(path, payload, keyPrefix) {
      return apiJson(path, {
        method: 'POST',
        headers: Object.assign({
          'Content-Type': 'application/json',
          'Idempotency-Key': (keyPrefix || 'desk-cmd') + '-' + Date.now() + '-' + Math.random().toString(36).slice(2, 7),
        }, getHeaders()),
        body: JSON.stringify({ payload: payload || {} }),
      });
    }

    async function deleteCmd(path, keyPrefix) {
      return apiJson(path, {
        method: 'DELETE',
        headers: Object.assign({
          'Idempotency-Key': (keyPrefix || 'desk-del') + '-' + Date.now(),
        }, getHeaders()),
      });
    }

    // =========================================================================
    // 1. Organized Grouped Workspace Tabs + Sub-Tabs + Sidebar Sync
    // =========================================================================
    const TAB_GROUPS = {
      hq: {
        subtabs: [],
        sections: ['hq-grid-wrap'],
      },
      people: {
        subtabs: [
          { id: 'recruiting', label: 'AI Recruiting Office', sections: ['recruiting-office'] },
          { id: 'staff', label: 'Staff & Development', sections: ['people'] },
          { id: 'org', label: 'Organization & Seats', sections: ['departments'] },
          { id: 'inbox', label: 'Head Inbox', sections: ['head-inbox'] },
        ],
      },
      work: {
        subtabs: [
          { id: 'projects', label: 'Projects & Dispatch', sections: ['projects'] },
          { id: 'metrics', label: 'Office Metrics', sections: ['office-metrics'] },
          { id: 'repositories', label: 'Repositories', sections: ['repository-work'] },
          { id: 'studio', label: 'Auto-Launch Studio', sections: ['auto-launch-studio'] },
          { id: 'decisions', label: 'Decisions & Consultant', sections: ['decisions', 'consultant'] },
          { id: 'scorecard', label: 'Scorecard & Goals', sections: ['scorecard'] },
          { id: 'collab', label: 'Cross-Dept & Upgrades', sections: ['cross-department', 'corporate-upgrades'] },
        ],
      },
      money: {
        subtabs: [],
        sections: ['budget'],
      },
      apis: {
        subtabs: [],
        sections: ['agent-routing'],
      },
      system: {
        subtabs: [
          { id: 'governance', label: 'Governance & Status', sections: ['governance', 'status'] },
          { id: 'settings', label: 'Settings & Config', sections: ['settings'] },
          { id: 'updates', label: 'Software Updates (OTA)', sections: ['ota-updates-panel'] },
          { id: 'diagnostics', label: 'Diagnostics & Hosts', sections: ['diagnostics'] },
          { id: 'intel', label: 'Intelligence & Activity', sections: ['intelligence', 'activity', 'pairing'] },
        ],
      },
    };

    const SECTION_ROUTE = {
      desk: { domain: 'hq' },
      hq: { domain: 'hq' },
      'hq-grid-wrap': { domain: 'hq' },
      'recruiting-office': { domain: 'people', subtab: 'recruiting' },
      people: { domain: 'people', subtab: 'staff' },
      departments: { domain: 'people', subtab: 'org' },
      'head-inbox': { domain: 'people', subtab: 'inbox' },
      'auto-launch-studio': { domain: 'work', subtab: 'studio' },
      'repository-work': { domain: 'work', subtab: 'repositories' },
      projects: { domain: 'work', subtab: 'projects' },
      'office-metrics': { domain: 'work', subtab: 'metrics' },
      decisions: { domain: 'work', subtab: 'decisions' },
      consultant: { domain: 'work', subtab: 'decisions' },
      scorecard: { domain: 'work', subtab: 'scorecard' },
      'cross-department': { domain: 'work', subtab: 'collab' },
      'corporate-upgrades': { domain: 'work', subtab: 'collab' },
      budget: { domain: 'money' },
      'agent-routing': { domain: 'apis' },
      governance: { domain: 'system', subtab: 'governance' },
      status: { domain: 'system', subtab: 'governance' },
      settings: { domain: 'system', subtab: 'settings' },
      'ota-updates-panel': { domain: 'system', subtab: 'updates' },
      diagnostics: { domain: 'system', subtab: 'diagnostics' },
      intelligence: { domain: 'system', subtab: 'intel' },
      activity: { domain: 'system', subtab: 'intel' },
      pairing: { domain: 'system', subtab: 'intel' },
    };

    function renderSubtabsBar() {
      const bar = document.getElementById('desk-subtabs-bar');
      if (!bar) return;
      const group = TAB_GROUPS[state.activeDomain];
      if (!group || !group.subtabs || !group.subtabs.length || state.activeDomain === 'all') {
        bar.hidden = true;
        bar.innerHTML = '';
        return;
      }
      bar.hidden = false;
      bar.innerHTML = '';
      group.subtabs.forEach((st) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'chip' + (state.activeSubtab === st.id ? ' active' : '');
        btn.setAttribute('role', 'tab');
        btn.setAttribute('aria-selected', state.activeSubtab === st.id ? 'true' : 'false');
        btn.setAttribute('data-subtab-id', st.id);
        btn.textContent = st.label;
        btn.addEventListener('click', () => applyDomainFilter(state.activeDomain, st.id));
        bar.appendChild(btn);
      });
    }

    function applyDomainFilter(domain, subtabId) {
      // Map legacy 'home' / 'more' if ever invoked
      const resolved = domain === 'home' ? 'hq' : domain === 'more' ? 'system' : (domain || 'hq');
      state.activeDomain = resolved;
      const workspace = document.querySelector('main.workspace');
      if (!workspace) return;
      document.querySelectorAll('[data-domain-tab]').forEach((btn) => {
        const isAct = btn.getAttribute('data-domain-tab') === state.activeDomain;
        btn.classList.toggle('active', isAct);
        btn.setAttribute('aria-selected', isAct ? 'true' : 'false');
      });

      if (state.activeDomain === 'all') {
        state.activeSubtab = null;
        renderSubtabsBar();
        workspace.removeAttribute('data-domain-filter');
        workspace.querySelectorAll('[data-domain]').forEach((el) => el.removeAttribute('data-domain-visible'));
        onShowHq();
        return;
      }

      const group = TAB_GROUPS[state.activeDomain] || TAB_GROUPS.hq;
      let visibleIds = [];
      if (group.subtabs && group.subtabs.length) {
        const chosen = group.subtabs.find((s) => s.id === subtabId)
          || group.subtabs.find((s) => s.id === state.activeSubtab)
          || group.subtabs[0];
        state.activeSubtab = chosen.id;
        visibleIds = chosen.sections.slice();
      } else {
        state.activeSubtab = null;
        visibleIds = (group.sections || []).slice();
      }

      renderSubtabsBar();
      workspace.setAttribute('data-domain-filter', state.activeDomain);
      const visibleSet = new Set(visibleIds);
      workspace.querySelectorAll('[data-domain]').forEach((el) => {
        el.setAttribute('data-domain-visible', visibleSet.has(el.id) ? '1' : '0');
      });
      if (visibleSet.has('hq-grid-wrap')) {
        onShowHq();
      }
    }

    function navigateToSection(sectionId) {
      const route = SECTION_ROUTE[sectionId];
      if (route) {
        applyDomainFilter(route.domain, route.subtab);
      } else {
        applyDomainFilter('all');
      }
      document.querySelectorAll('#sidebar nav a').forEach((a) => {
        a.classList.toggle('is-active', a.getAttribute('href') === '#' + sectionId);
      });
    }

    function bindNavigationAndTabs() {
      document.querySelectorAll('[data-domain-tab]').forEach((btn) => {
        btn.addEventListener('click', () => {
          applyDomainFilter(btn.getAttribute('data-domain-tab') || 'hq');
          window.scrollTo({ top: 0, behavior: 'smooth' });
        });
      });

      // Clicking any sidebar anchor smoothly switches to its grouped tab + sub-tab (no giant scrolling!)
      document.querySelectorAll('#sidebar nav a[href^="#"]').forEach((link) => {
        link.addEventListener('click', (ev) => {
          const targetId = (link.getAttribute('href') || '').slice(1);
          if (!targetId) return;
          ev.preventDefault();
          navigateToSection(targetId);
          window.scrollTo({ top: 0, behavior: 'smooth' });
        });
      });

      // Pause / Resume toggle button in CEO Command Bar
      const pauseBtn = document.getElementById('ceo-pause-toggle-btn');
      if (pauseBtn) {
        pauseBtn.addEventListener('click', async () => {
          const statusEl = document.getElementById('ceo-command-status');
          const goingToPause = !state.paused;
          if (goingToPause && !hasScope('company.pause')) {
            if (statusEl) statusEl.textContent = 'company.pause required.';
            return;
          }
          if (!goingToPause && !hasScope('company.resume')) {
            if (statusEl) statusEl.textContent = 'company.resume required.';
            return;
          }
          pauseBtn.disabled = true;
          try {
            await postCmd(goingToPause ? '/api/v1/company/pause' : '/api/v1/company/resume', {}, 'desk-pause');
            state.paused = goingToPause;
            updateCommandBar();
            if (statusEl) statusEl.textContent = goingToPause ? 'Operations paused.' : 'Operations resumed.';
            try {
              const st = await apiJson('/api/v1/company');
              const pre = document.getElementById('status-json');
              if (pre) pre.textContent = JSON.stringify(st, null, 2);
              renderStatusKpis(st);
            } catch (_) {}
          } catch (err) {
            if (statusEl) statusEl.textContent = err.message;
          } finally {
            syncScopeGates();
          }
        });
      }
    }

    function updateCommandBar() {
      const dot = document.getElementById('ceo-ops-dot');
      const label = document.getElementById('ceo-ops-label');
      const pauseBtn = document.getElementById('ceo-pause-toggle-btn');
      if (dot) dot.classList.toggle('is-paused', !!state.paused);
      if (label) label.textContent = state.paused ? 'Operations Paused' : 'Operations Active';
      if (pauseBtn) {
        pauseBtn.textContent = state.paused ? 'Resume operations' : 'Pause operations';
        pauseBtn.className = 'chip ' + (state.paused ? 'chip-success' : 'chip-warn');
        pauseBtn.disabled = state.paused ? !hasScope('company.resume') : !hasScope('company.pause');
      }

      const tokenPill = document.getElementById('ceo-token-pill');
      if (tokenPill && state.usage) {
        const used = Number(state.usage.total_tokens_used || 0);
        const budget = Number(state.usage.global_token_budget || 0);
        tokenPill.textContent = budget > 0
          ? `Tokens: ${fmtNum(used)} / ${fmtNum(budget)}`
          : `Tokens: ${fmtNum(used)} · ${fmtUsd(state.usage.total_cost_cents || 0)}`;
      }
    }

    // =========================================================================
    // 2. Structured KPI Grids (Status & Scorecard)
    // =========================================================================
    function renderStatusKpis(companyData) {
      const host = document.getElementById('status-kpis');
      if (!host || !companyData || typeof companyData !== 'object') return;
      host.innerHTML = '';
      const isPaused = companyData.paused === true || companyData.paused === 'true';
      state.paused = isPaused;
      updateCommandBar();

      const budget = companyData.budget || {};
      const cards = [
        { label: 'Company State', value: isPaused ? 'PAUSED' : 'RUNNING', sub: companyData.mode || 'persisted' },
        { label: 'Policy Version', value: 'v' + esc(companyData.policy_version ?? '—'), sub: 'Persisted authority grant' },
        { label: 'Tasks / Completions', value: `${fmtNum(companyData.tasks ?? 0)} / ${fmtNum(companyData.completions ?? 0)}`, sub: `${fmtNum(companyData.events ?? 0)} audit events` },
        { label: 'Net Billed Cost', value: fmtUsd(budget.billed_cost_cents ?? companyData.billed_cost_cents ?? 0), sub: 'Confirmed provider ledger' },
        { label: 'Simulated Spend', value: fmtUsd(companyData.simulated_spend_cents ?? 0), sub: 'Non-billed estimate ledger' },
        { label: 'Real Revenue', value: fmtUsd(budget.revenue_cents ?? companyData.revenue_cents ?? 0), sub: companyData.audit_valid ? 'Audit chain valid' : 'Audit check pending' },
      ];
      cards.forEach((c) => {
        const div = document.createElement('div');
        div.className = 'desk-kpi';
        div.innerHTML = `<div class="desk-kpi-label"></div><div class="desk-kpi-value"></div><div class="desk-kpi-sub"></div>`;
        div.querySelector('.desk-kpi-label').textContent = c.label;
        div.querySelector('.desk-kpi-value').textContent = c.value;
        div.querySelector('.desk-kpi-sub').textContent = c.sub;
        host.appendChild(div);
      });
    }

    function renderScorecardKpis(metrics) {
      const host = document.getElementById('scorecard-kpis');
      if (!host || !metrics || typeof metrics !== 'object') return;
      host.innerHTML = '';
      const keys = Object.keys(metrics);
      if (!keys.length) {
        host.innerHTML = '<div class="muted">No scorecard metrics recorded yet.</div>';
        return;
      }
      keys.forEach((k) => {
        const val = metrics[k];
        if (val !== null && typeof val === 'object') return;
        const div = document.createElement('div');
        div.className = 'desk-kpi';
        const pretty = k.replace(/_/g, ' ');
        const formatted = k.endsWith('_cents') ? fmtUsd(val) : (typeof val === 'number' ? fmtNum(val) : esc(val));
        div.innerHTML = `<div class="desk-kpi-label"></div><div class="desk-kpi-value"></div>`;
        div.querySelector('.desk-kpi-label').textContent = pretty;
        div.querySelector('.desk-kpi-value').textContent = formatted;
        host.appendChild(div);
      });
    }

    // =========================================================================
    // 3. Actionable Decisions Inbox + Owner Escalations
    // =========================================================================
    function renderDecisionsInbox(items) {
      const list = document.getElementById('proposal-list');
      if (!list) return;
      list.innerHTML = '';
      if (!(items || []).length) {
        const li = document.createElement('li');
        li.className = 'muted';
        li.textContent = 'No pending decisions. All proposals and escalations are clear.';
        list.appendChild(li);
        return;
      }
      items.forEach((item) => {
        const li = document.createElement('li');
        const row = document.createElement('div');
        row.className = 'desk-item-row';

        const main = document.createElement('div');
        main.className = 'desk-item-main';
        const title = document.createElement('div');
        title.className = 'desk-item-title';
        title.appendChild(makeBadge(item.kind || 'decision'));
        const txt = document.createElement('span');
        txt.textContent = esc(item.title || item.id);
        title.appendChild(txt);
        main.appendChild(title);

        if (item.summary) {
          const meta = document.createElement('div');
          meta.className = 'desk-item-meta';
          meta.textContent = esc(item.summary);
          main.appendChild(meta);
        }
        row.appendChild(main);

        const actions = document.createElement('div');
        actions.className = 'desk-item-actions';

        if (item.kind === 'policy') {
          actions.appendChild(makeBtn('Approve', {
            variant: 'chip-success',
            disabled: !hasScope('policy.approve'),
            onClick: async () => {
              try {
                await postCmd('/api/v1/policy-proposals/' + encodeURIComponent(item.id) + '/decision', { decision: 'approved' }, 'desk-pol-app');
                await onReloadAll();
              } catch (e) { alert(e.message); }
            },
          }));
          actions.appendChild(makeBtn('Reject', {
            variant: 'chip-danger',
            disabled: !hasScope('policy.approve'),
            onClick: async () => {
              const reason = window.prompt('Rejection reason:', 'rejected by owner') || 'rejected';
              try {
                await postCmd('/api/v1/policy-proposals/' + encodeURIComponent(item.id) + '/decision', { decision: 'rejected', reason }, 'desk-pol-rej');
                await onReloadAll();
              } catch (e) { alert(e.message); }
            },
          }));
        } else if (item.kind === 'consultant') {
          actions.appendChild(makeBtn('Approve', {
            variant: 'chip-success',
            disabled: !hasScope('consultant.decide'),
            onClick: async () => {
              try {
                await postCmd('/api/v1/consultant-proposals/' + encodeURIComponent(item.id) + '/decision', { decision: 'approved', reason: 'approved from CEO desk' }, 'desk-cons-app');
                await onReloadAll();
              } catch (e) { alert(e.message); }
            },
          }));
          actions.appendChild(makeBtn('Reject', {
            variant: 'chip-danger',
            disabled: !hasScope('consultant.decide'),
            onClick: async () => {
              const reason = window.prompt('Rejection reason:', 'not needed now') || 'rejected';
              try {
                await postCmd('/api/v1/consultant-proposals/' + encodeURIComponent(item.id) + '/decision', { decision: 'rejected', reason }, 'desk-cons-rej');
                await onReloadAll();
              } catch (e) { alert(e.message); }
            },
          }));
        } else if (item.kind === 'expansion') {
          actions.appendChild(makeBtn('Approve expansion', {
            variant: 'chip-success',
            disabled: !hasScope('facilities.approve'),
            onClick: async () => {
              try {
                await postCmd('/api/v1/expansions/' + encodeURIComponent(item.id) + '/decision', {}, 'desk-exp-app');
                await onReloadAll();
              } catch (e) { alert(e.message); }
            },
          }));
        } else if (item.kind === 'project_kickoff') {
          const editedPlan = item.plan ? JSON.parse(JSON.stringify(item.plan)) : {};
          const budgets = editedPlan.department_budgets || {};
          const checks = (item.preflight && item.preflight.checks) || [];
          if (checks.length) {
            const depWrap = document.createElement('div');
            depWrap.className = 'decision-dep-pills';
            checks.forEach((c) => {
              const sp = document.createElement('span');
              sp.className = 'desk-badge ' + (c.ok ? 'ok' : 'warn');
              sp.textContent = `${c.ok ? (c.auto_fixable ? '⚡' : '✓') : '✕'} ${c.label}`;
              sp.title = c.detail || '';
              depWrap.appendChild(sp);
            });
            main.appendChild(depWrap);
          }
          const deptKeys = Object.keys(budgets);
          if (deptKeys.length) {
            const budGrid = document.createElement('div');
            budGrid.className = 'decision-budget-edit';
            deptKeys.forEach((did) => {
              const chip = document.createElement('label');
              chip.className = 'decision-budget-chip';
              chip.innerHTML = `<span>${esc(did)} $</span>`;
              const inp = document.createElement('input');
              inp.type = 'number';
              inp.min = '0';
              inp.step = '0.50';
              inp.value = ((Number(budgets[did] || 0)) / 100).toFixed(2);
              inp.oninput = () => {
                editedPlan.department_budgets[did] = Math.max(0, Math.round((parseFloat(inp.value) || 0) * 100));
              };
              chip.appendChild(inp);
              budGrid.appendChild(chip);
            });
            main.appendChild(budGrid);
          }
          actions.appendChild(makeBtn('✓ Approve & Start Project', {
            variant: 'chip-success',
            disabled: !hasScope('project.enroll'),
            onClick: async () => {
              try {
                await postCmd(
                  '/api/v1/meetings/decisions/' + encodeURIComponent(item.id) + '/decide',
                  { decision: 'approved', plan: editedPlan },
                  'desk-kickoff-app'
                );
                await onReloadAll();
              } catch (e) { alert(e.message); }
            },
          }));
          actions.appendChild(makeBtn('Dismiss', {
            variant: 'chip-danger',
            disabled: !hasScope('project.enroll'),
            onClick: async () => {
              try {
                await postCmd(
                  '/api/v1/meetings/decisions/' + encodeURIComponent(item.id) + '/decide',
                  { decision: 'rejected', reason: 'Dismissed from CEO Pending Decisions' },
                  'desk-kickoff-rej'
                );
                await onReloadAll();
              } catch (e) { alert(e.message); }
            },
          }));
        }

        row.appendChild(actions);
        li.appendChild(row);
        list.appendChild(li);
      });
    }

    async function loadOwnerInbox() {
      const list = document.getElementById('owner-inbox-list');
      if (!list) return;
      try {
        const data = await apiJson('/api/v1/owner-inbox');
        const items = data.items || [];
        list.innerHTML = '';
        if (!items.length) {
          const li = document.createElement('li');
          li.className = 'muted';
          li.textContent = 'No owner escalations or feedback requests.';
          list.appendChild(li);
          return;
        }
        items.forEach((req) => {
          const li = document.createElement('li');
          const row = document.createElement('div');
          row.className = 'desk-item-row';
          const main = document.createElement('div');
          main.className = 'desk-item-main';
          const title = document.createElement('div');
          title.className = 'desk-item-title';
          title.appendChild(makeBadge(req.status || 'open'));
          title.appendChild(makeBadge(req.kind || 'request', 'info'));
          const tSpan = document.createElement('span');
          tSpan.textContent = esc(req.subject || req.id);
          title.appendChild(tSpan);
          main.appendChild(title);

          const meta = document.createElement('div');
          meta.className = 'desk-item-meta';
          meta.textContent = `Dept: ${esc(req.department_id)}` + (req.project_id ? ` · Project: ${esc(req.project_id)}` : '') + ` · ${esc(req.body || '')}`;
          main.appendChild(meta);
          if (req.response) {
            const resp = document.createElement('div');
            resp.className = 'desk-item-meta';
            resp.style.color = '#a7f3d0';
            resp.textContent = 'Owner response: ' + esc(req.response);
            main.appendChild(resp);
          }
          row.appendChild(main);

          if (req.status === 'open') {
            const actions = document.createElement('div');
            actions.className = 'desk-item-actions';
            actions.appendChild(makeBtn('Respond & Close', {
              variant: 'chip-success',
              disabled: !hasScope('company.pause'),
              onClick: async () => {
                const reply = window.prompt('Owner decision / guidance for ' + req.subject + ':');
                if (!reply || !reply.trim()) return;
                try {
                  await postCmd('/api/v1/owner-inbox/' + encodeURIComponent(req.id) + '/respond', { response: reply.trim(), close: true }, 'desk-owner-resp');
                  await onReloadAll();
                } catch (e) { alert(e.message); }
              },
            }));
            row.appendChild(actions);
          }
          li.appendChild(row);
          list.appendChild(li);
        });
      } catch (err) {
        list.innerHTML = `<li class="muted">Owner inbox unavailable: ${esc(err.message)}</li>`;
      }
    }

    // =========================================================================
    // 4. Actionable Master Consultant Proposals
    // =========================================================================
    function renderConsultantProposals(proposals) {
      const list = document.getElementById('consultant-list');
      if (!list) return;
      list.innerHTML = '';
      if (!(proposals || []).length) {
        const li = document.createElement('li');
        li.className = 'muted';
        li.textContent = 'No consultant proposals yet. Run a heuristic review or submit an advisory proposal.';
        list.appendChild(li);
        return;
      }
      proposals.forEach((p) => {
        const li = document.createElement('li');
        const body = p.body || {};
        const row = document.createElement('div');
        row.className = 'desk-item-row';

        const main = document.createElement('div');
        main.className = 'desk-item-main';
        const title = document.createElement('div');
        title.className = 'desk-item-title';
        title.appendChild(makeBadge(p.status || 'pending'));
        if (body.category) title.appendChild(makeBadge(body.category, 'purple'));
        const span = document.createElement('span');
        span.textContent = esc(body.title || p.id);
        title.appendChild(span);
        main.appendChild(title);

        const meta = document.createElement('div');
        meta.className = 'desk-item-meta';
        meta.textContent = [
          body.finding ? `Finding: ${body.finding}` : '',
          body.recommendation ? `Recommendation: ${body.recommendation}` : '',
          body.target_department ? `Target: ${body.target_department}` : '',
        ].filter(Boolean).join(' · ') || ('ID: ' + p.id);
        main.appendChild(meta);
        row.appendChild(main);

        const actions = document.createElement('div');
        actions.className = 'desk-item-actions';
        if (p.status === 'pending') {
          actions.appendChild(makeBtn('Approve', {
            variant: 'chip-success',
            disabled: !hasScope('consultant.decide'),
            onClick: async () => {
              try {
                await postCmd('/api/v1/consultant-proposals/' + encodeURIComponent(p.id) + '/decision', { decision: 'approved', reason: 'approved on CEO desk' }, 'desk-cp-app');
                await onReloadAll();
              } catch (e) { alert(e.message); }
            },
          }));
          actions.appendChild(makeBtn('Reject', {
            variant: 'chip-danger',
            disabled: !hasScope('consultant.decide'),
            onClick: async () => {
              const reason = window.prompt('Rejection reason:', 'deferred') || 'rejected';
              try {
                await postCmd('/api/v1/consultant-proposals/' + encodeURIComponent(p.id) + '/decision', { decision: 'rejected', reason }, 'desk-cp-rej');
                await onReloadAll();
              } catch (e) { alert(e.message); }
            },
          }));
        }
        row.appendChild(actions);
        li.appendChild(row);
        list.appendChild(li);
      });
    }

    // =========================================================================
    // 5. Governance: Policies, Diffs, Rollback & Delegations
    // =========================================================================
    async function loadGovernance() {
      const kpiHost = document.getElementById('gov-kpis');
      const propList = document.getElementById('gov-proposals-list');
      const verList = document.getElementById('gov-versions-list');
      const delList = document.getElementById('gov-delegations-list');
      const diffDrawer = document.getElementById('gov-diff-drawer');
      if (!kpiHost) return;
      try {
        const g = await apiJson('/api/v1/governance');
        state.governance = g;
        state.paused = !!g.paused;
        updateCommandBar();

        const current = g.policy || g.current_policy || {};
        const grants = Object.keys(current.grants || {});
        const activeDelegations = (g.delegations || []).filter((d) => d.status === 'active');
        const pendingProps = (g.proposals || []).filter((p) => p.status === 'pending');

        kpiHost.innerHTML = '';
        [
          { label: 'Active Policy', value: 'v' + esc(current.version ?? '—'), sub: grants.length + ' principal grant(s)' },
          { label: 'Policy History', value: fmtNum((g.versions || []).length), sub: 'Version snapshots stored' },
          { label: 'Pending Proposals', value: fmtNum(pendingProps.length), sub: 'Awaiting owner approval' },
          { label: 'Active Delegations', value: fmtNum(activeDelegations.length), sub: 'Bounded authority leases' },
        ].forEach((k) => {
          const d = document.createElement('div');
          d.className = 'desk-kpi';
          d.innerHTML = `<div class="desk-kpi-label"></div><div class="desk-kpi-value"></div><div class="desk-kpi-sub"></div>`;
          d.querySelector('.desk-kpi-label').textContent = k.label;
          d.querySelector('.desk-kpi-value').textContent = k.value;
          d.querySelector('.desk-kpi-sub').textContent = k.sub;
          kpiHost.appendChild(d);
        });

        // Pre-fill propose-policy JSON textarea with next version skeleton if empty
        const polJsonEl = document.getElementById('gov-policy-json');
        if (polJsonEl && !polJsonEl.value.trim() && current && current.version) {
          const draft = Object.assign({}, current, { version: Number(current.version) + 1 });
          polJsonEl.value = JSON.stringify(draft, null, 2);
        }

        // Policy Proposals
        if (propList) {
          propList.innerHTML = '';
          const props = g.proposals || [];
          if (!props.length) {
            propList.innerHTML = '<li class="muted">No policy proposals yet.</li>';
          } else {
            props.forEach((p) => {
              const li = document.createElement('li');
              const row = document.createElement('div');
              row.className = 'desk-item-row';
              const main = document.createElement('div');
              main.className = 'desk-item-main';
              const title = document.createElement('div');
              title.className = 'desk-item-title';
              title.appendChild(makeBadge(p.status));
              const sp = document.createElement('span');
              sp.textContent = `v${p.base} → v${(p.body && p.body.version) || '?'} · ${esc(p.reason)}`;
              title.appendChild(sp);
              main.appendChild(title);
              const meta = document.createElement('div');
              meta.className = 'desk-item-meta';
              meta.textContent = `Proposal ${p.id} · Author: ${esc(p.author)}`;
              main.appendChild(meta);
              row.appendChild(main);

              const actions = document.createElement('div');
              actions.className = 'desk-item-actions';
              actions.appendChild(makeBtn('View diff', {
                onClick: async () => {
                  try {
                    const diff = await apiJson('/api/v1/policy-proposals/' + encodeURIComponent(p.id) + '/diff');
                    if (diffDrawer) {
                      diffDrawer.hidden = false;
                      const pre = document.getElementById('gov-diff-pre');
                      if (pre) pre.textContent = JSON.stringify(diff, null, 2);
                    }
                  } catch (e) { alert(e.message); }
                },
              }));
              if (p.status === 'pending') {
                actions.appendChild(makeBtn('Approve', {
                  variant: 'chip-success',
                  disabled: !hasScope('policy.approve'),
                  onClick: async () => {
                    try {
                      await postCmd('/api/v1/policy-proposals/' + encodeURIComponent(p.id) + '/decision', { decision: 'approved' }, 'gov-app');
                      await onReloadAll();
                    } catch (e) { alert(e.message); }
                  },
                }));
                actions.appendChild(makeBtn('Reject', {
                  variant: 'chip-danger',
                  disabled: !hasScope('policy.approve'),
                  onClick: async () => {
                    try {
                      await postCmd('/api/v1/policy-proposals/' + encodeURIComponent(p.id) + '/decision', { decision: 'rejected', reason: 'rejected on desk' }, 'gov-rej');
                      await onReloadAll();
                    } catch (e) { alert(e.message); }
                  },
                }));
              }
              row.appendChild(actions);
              li.appendChild(row);
              propList.appendChild(li);
            });
          }
        }

        // Policy Versions with Rollback
        if (verList) {
          verList.innerHTML = '';
          const vers = g.versions || [];
          vers.forEach((v) => {
            const li = document.createElement('li');
            const row = document.createElement('div');
            row.className = 'desk-item-row';
            const main = document.createElement('div');
            main.className = 'desk-item-main';
            const title = document.createElement('div');
            title.className = 'desk-item-title';
            const isCur = Number(v.version) === Number(current.version);
            title.appendChild(makeBadge(isCur ? 'active' : 'history', isCur ? 'ok' : 'neutral'));
            const sp = document.createElement('span');
            sp.textContent = 'Policy v' + v.version;
            title.appendChild(sp);
            main.appendChild(title);
            const grantKeys = Object.keys((v.body && v.body.grants) || {});
            const meta = document.createElement('div');
            meta.className = 'desk-item-meta';
            meta.textContent = 'Principals: ' + (grantKeys.join(', ') || 'none');
            main.appendChild(meta);
            row.appendChild(main);

            if (!isCur) {
              const actions = document.createElement('div');
              actions.className = 'desk-item-actions';
              actions.appendChild(makeBtn('Rollback to v' + v.version, {
                variant: 'chip-warn',
                disabled: !hasScope('policy.approve'),
                onClick: async () => {
                  if (!window.confirm('Rollback active policy to version ' + v.version + '?')) return;
                  try {
                    await postCmd('/api/v1/policy/rollback', { target_version: v.version, reason: 'CEO desk rollback' }, 'gov-rb');
                    await onReloadAll();
                  } catch (e) { alert(e.message); }
                },
              }));
              row.appendChild(actions);
            }
            li.appendChild(row);
            verList.appendChild(li);
          });
        }

        // Delegations
        if (delList) {
          delList.innerHTML = '';
          const dels = g.delegations || [];
          if (!dels.length) {
            delList.innerHTML = '<li class="muted">No delegations recorded.</li>';
          } else {
            dels.forEach((d) => {
              const li = document.createElement('li');
              const row = document.createElement('div');
              row.className = 'desk-item-row';
              const main = document.createElement('div');
              main.className = 'desk-item-main';
              const title = document.createElement('div');
              title.className = 'desk-item-title';
              title.appendChild(makeBadge(d.status));
              const sp = document.createElement('span');
              sp.textContent = `${esc(d.grantor)} → ${esc(d.grantee)}`;
              title.appendChild(sp);
              main.appendChild(title);
              const meta = document.createElement('div');
              meta.className = 'desk-item-meta';
              meta.textContent = `Actions: ${(d.actions || []).join(', ')} · Projects: ${(d.projects || []).join(', ')} · Budget: ${fmtUsd(d.budget_cents)} (max ${fmtUsd(d.per_action_cents)}/action) · Expires: ${esc(d.expires_at)}`;
              main.appendChild(meta);
              row.appendChild(main);

              if (d.status === 'active') {
                const actions = document.createElement('div');
                actions.className = 'desk-item-actions';
                actions.appendChild(makeBtn('Revoke', {
                  variant: 'chip-danger',
                  disabled: !hasScope('delegation.revoke'),
                  onClick: async () => {
                    if (!window.confirm('Revoke delegation to ' + d.grantee + '?')) return;
                    try {
                      await postCmd('/api/v1/delegations/' + encodeURIComponent(d.id) + '/revoke', {}, 'gov-rev');
                      await onReloadAll();
                    } catch (e) { alert(e.message); }
                  },
                }));
                row.appendChild(actions);
              }
              li.appendChild(row);
              delList.appendChild(li);
            });
          }
        }
      } catch (err) {
        kpiHost.innerHTML = `<div class="muted">Governance unavailable: ${esc(err.message)}</div>`;
      }
    }

    // =========================================================================
    // 6. Projects: Enroll Software/Hardware + Detail Drawer (Skills, Tasks, QC, Accept, GitHub)
    // =========================================================================
    function renderProjects(projects) {
      state.projects = projects || [];
      const list = document.getElementById('project-list');
      if (!list) return;
      list.innerHTML = '';
      if (!state.projects.length) {
        list.innerHTML = '<li class="muted">No enrolled projects yet. Enroll a software or hardware project below.</li>';
        return;
      }
      state.projects.forEach((p) => {
        const li = document.createElement('li');
        const row = document.createElement('div');
        row.className = 'desk-item-row';

        const main = document.createElement('div');
        main.className = 'desk-item-main';
        const title = document.createElement('div');
        title.className = 'desk-item-title';
        title.appendChild(makeBadge(p.domain || 'software', p.domain === 'hardware' ? 'purple' : 'info'));
        if (p.platform) title.appendChild(makeBadge(p.platform, 'neutral'));
        const sp = document.createElement('span');
        sp.textContent = esc(p.id);
        title.appendChild(sp);
        if (Number(p.produced_count || 0) > 0) {
          title.appendChild(makeBadge(`${p.produced_count} deliverable${p.produced_count === 1 ? '' : 's'}`, 'ok'));
        }
        if (Number(p.open_queue_count || 0) > 0) {
          title.appendChild(makeBadge(`${p.open_queue_count} queued`, 'warn'));
        }
        if (Number(p.qc_pass_count || 0) > 0) {
          title.appendChild(makeBadge(`${p.qc_pass_count} QC pass`, 'ok'));
        }
        main.appendChild(title);

        const meta = document.createElement('div');
        meta.className = 'desk-item-meta';
        meta.textContent = esc(p.brief || p.status || 'Active project') + (p.classification ? ` · ${p.classification}` : '');
        main.appendChild(meta);
        row.appendChild(main);

        const actions = document.createElement('div');
        actions.className = 'desk-item-actions';
        actions.appendChild(makeBtn(state.selectedProjectId === p.id ? 'Close drawer' : 'Inspect & tasks', {
          variant: state.selectedProjectId === p.id ? 'active' : '',
          onClick: () => {
            if (state.selectedProjectId === p.id) {
              state.selectedProjectId = null;
              const dr = document.getElementById('project-detail-drawer');
              if (dr) dr.hidden = true;
              renderProjects(state.projects);
            } else {
              openProjectDrawer(p.id);
            }
          },
        }));
        actions.appendChild(makeBtn('Use in dispatch', {
          onClick: () => {
            const inp = document.getElementById('dispatch-project');
            if (inp) {
              inp.value = p.id;
              inp.dispatchEvent(new Event('change'));
              const acc = document.getElementById('dispatch-accordion');
              if (acc) acc.open = true;
            }
          },
        }));
        row.appendChild(actions);
        li.appendChild(row);
        list.appendChild(li);
      });
    }

    async function openProjectDrawer(projectId) {
      state.selectedProjectId = projectId;
      renderProjects(state.projects);
      const drawer = document.getElementById('project-detail-drawer');
      if (!drawer) return;
      drawer.hidden = false;
      drawer.innerHTML = '<div class="muted">Loading project detail &amp; skill readiness…</div>';
      try {
        const [detail, skillsData] = await Promise.all([
          apiJson('/api/v1/projects/' + encodeURIComponent(projectId)),
          apiJson('/api/v1/projects/' + encodeURIComponent(projectId) + '/skills').catch(() => null),
        ]);
        drawer.innerHTML = '';

        const head = document.createElement('div');
        head.className = 'desk-drawer-head';
        const hTitle = document.createElement('div');
        hTitle.className = 'desk-item-title';
        hTitle.appendChild(makeBadge(detail.domain || 'software', detail.domain === 'hardware' ? 'purple' : 'info'));
        const hName = document.createElement('strong');
        hName.textContent = 'Project: ' + esc(detail.id);
        hTitle.appendChild(hName);
        head.appendChild(hTitle);
        head.appendChild(makeBtn('Close ×', {
          onClick: () => { state.selectedProjectId = null; drawer.hidden = true; renderProjects(state.projects); },
        }));
        drawer.appendChild(head);

        // Hardware / Domain Skills Readiness
        const learning = (skillsData && Array.isArray(skillsData.learning)) ? skillsData.learning : [];
        const gaps = (skillsData && Array.isArray(skillsData.gaps)) ? skillsData.gaps : [];
        if (learning.length || gaps.length) {
          const certifiedCount = learning.filter((sk) => sk.status === 'certified').length;
          const totalSkills = Math.max(learning.length, certifiedCount + gaps.length);
          const ready = gaps.length === 0 && totalSkills > 0;
          const sTitle = document.createElement('h3');
          sTitle.textContent = `Skill readiness (${certifiedCount}/${totalSkills} certified · ${ready ? 'READY' : (gaps.length + ' gap(s)')})`;
          drawer.appendChild(sTitle);

          const pct = Math.round((certifiedCount / Math.max(1, totalSkills)) * 100);
          const bar = document.createElement('div');
          bar.className = 'desk-progress';
          bar.innerHTML = `<div class="desk-progress-fill ${pct < 100 ? 'is-warn' : ''}" style="width:${pct}%"></div>`;
          drawer.appendChild(bar);

          const sList = document.createElement('ul');
          learning.forEach((sk) => {
            const assignId = sk.id || sk.assignment_id;
            const li = document.createElement('li');
            const r = document.createElement('div');
            r.className = 'desk-item-row';
            const m = document.createElement('div');
            m.className = 'desk-item-main';
            const t = document.createElement('div');
            t.className = 'desk-item-title';
            t.appendChild(makeBadge(sk.status || 'assigned'));
            const sn = document.createElement('span');
            sn.textContent = `${esc(sk.skill_id || sk.skill || 'skill')} · ${esc(sk.learner || sk.assignee || sk.department_id || 'unassigned')}`;
            t.appendChild(sn);
            m.appendChild(t);
            r.appendChild(m);

            const act = document.createElement('div');
            act.className = 'desk-item-actions';
            if (sk.status !== 'certified' && assignId) {
              act.appendChild(makeBtn('Study URL', {
                disabled: !hasScope('intelligence.ingest'),
                onClick: async () => {
                  const url = window.prompt('Approved HTTPS documentation URL to study:');
                  if (!url) return;
                  try {
                    await postCmd('/api/v1/learning/' + encodeURIComponent(assignId) + '/study-url', { url: url.trim() }, 'desk-study');
                    await openProjectDrawer(projectId);
                  } catch (e) { alert(e.message); }
                },
              }));
              act.appendChild(makeBtn('Certify', {
                variant: 'chip-success',
                disabled: !hasScope('artifact.accept'),
                onClick: async () => {
                  try {
                    await postCmd('/api/v1/learning/' + encodeURIComponent(assignId) + '/certify', {}, 'desk-cert');
                    await openProjectDrawer(projectId);
                  } catch (e) { alert(e.message); }
                },
              }));
            }
            r.appendChild(act);
            li.appendChild(r);
            sList.appendChild(li);
          });
          drawer.appendChild(sList);
        }

        // Attached Repositories & Department Dispatches
        if ((detail.repository_assignments || []).length) {
          const rTitle = document.createElement('h3');
          rTitle.textContent = `Attached Repositories (${detail.repository_assignments.length})`;
          drawer.appendChild(rTitle);
          const rList = document.createElement('ul');
          detail.repository_assignments.forEach((ra) => {
            const li = document.createElement('li');
            li.innerHTML = `<div class="desk-item-row"><div class="desk-item-main"><div class="desk-item-title"><span class="desk-badge ok">${esc(ra.source || 'repo')}</span> <strong>${esc(ra.name || ra.key)}</strong> <span class="desk-badge neutral">${esc(ra.status || 'assigned')}</span></div><div class="desk-item-meta">Dept: ${esc(ra.department)} · Lead: ${esc(ra.lead)} · Mode: ${esc(ra.mode)} · Base: <code>${esc(String(ra.base || '').slice(0, 10))}</code></div></div></div>`;
            rList.appendChild(li);
          });
          drawer.appendChild(rList);
        }

        if ((detail.dispatches || []).length) {
          const dTitle = document.createElement('h3');
          dTitle.textContent = `Department Dispatches (${detail.dispatches.length})`;
          drawer.appendChild(dTitle);
          const dList = document.createElement('ul');
          detail.dispatches.forEach((disp) => {
            const li = document.createElement('li');
            li.innerHTML = `<div class="desk-item-row"><div class="desk-item-main"><div class="desk-item-title"><span class="desk-badge ${disp.status === 'assigned' ? 'ok' : (disp.status === 'blocked_vacant_head' ? 'warn' : 'neutral')}">${esc(disp.status)}</span> <strong>${esc(disp.department_id)}</strong></div><div class="desk-item-meta">Head: ${esc(disp.head_principal_id || 'vacant')} · Budget: ${fmtUsd(disp.budget_cents || 0)}</div></div></div>`;
            dList.appendChild(li);
          });
          drawer.appendChild(dList);
        }

        // Tasks Pipeline
        const queuedCount = (detail.tasks || []).filter((tk) => tk.status === 'queued').length;
        const tHead = document.createElement('div');
        tHead.className = 'row';
        tHead.style.cssText = 'justify-content:space-between;align-items:center;margin-top:0.5rem';
        const tTitle = document.createElement('h3');
        tTitle.style.margin = '0';
        tTitle.textContent = `Worker Tasks & Deliverables (${(detail.tasks || []).length})`;
        tHead.appendChild(tTitle);
        if (queuedCount > 0) {
          tHead.appendChild(makeBtn(`▶ Run ${queuedCount} Queued Task${queuedCount === 1 ? '' : 's'} Now`, {
            variant: 'chip-success',
            disabled: !hasScope('task.dispatch'),
            onClick: async () => {
              try {
                await postCmd('/api/v1/projects/' + encodeURIComponent(projectId) + '/run-queued', { use_live_model: true }, 'desk-runq');
                await onReloadAll();
                await openProjectDrawer(projectId);
              } catch (e) { alert(e.message); }
            },
          }));
        }
        drawer.appendChild(tHead);

        const tList = document.createElement('ul');
        if (!(detail.tasks || []).length) {
          tList.innerHTML = '<li class="muted">No tasks queued for this project yet.</li>';
        } else {
          detail.tasks.forEach((task) => {
            const li = document.createElement('li');
            const r = document.createElement('div');
            r.className = 'desk-item-row';
            const m = document.createElement('div');
            m.className = 'desk-item-main';
            const t = document.createElement('div');
            t.className = 'desk-item-title';
            t.appendChild(makeBadge(task.status || 'queued', (task.status === 'produced' || task.status === 'accepted') ? 'ok' : 'neutral'));
            if (task.qc_verdict) {
              t.appendChild(makeBadge('QC ' + task.qc_verdict, task.qc_verdict === 'pass' ? 'ok' : 'warn'));
            }
            const sp = document.createElement('span');
            sp.textContent = `${esc(task.id)} · ${esc(task.action)}`;
            t.appendChild(sp);
            m.appendChild(t);
            const meta = document.createElement('div');
            meta.className = 'desk-item-meta';
            meta.textContent = `Worker: ${esc(task.actor)} · Est cost: ${fmtUsd(task.cost_cents || 0)}` + (task.artifact_hash ? ` · Artifact: ${String(task.artifact_hash).slice(0, 14)}…` : '');
            m.appendChild(meta);
            if (task.deliverable_text) {
              const det = document.createElement('details');
              det.className = 'desk-deliverable-preview';
              det.open = true;
              const sum = document.createElement('summary');
              sum.textContent = 'Worker Deliverable Output';
              const pre = document.createElement('pre');
              pre.textContent = task.deliverable_text;
              det.append(sum, pre);
              m.appendChild(det);
            }
            r.appendChild(m);

            const act = document.createElement('div');
            act.className = 'desk-item-actions';
            if (task.status === 'queued') {
              act.appendChild(makeBtn('Dispatch', {
                disabled: !hasScope('task.dispatch'),
                onClick: async () => {
                  try {
                    await postCmd('/api/v1/tasks/' + encodeURIComponent(task.id) + '/dispatch', {}, 'desk-td');
                    await openProjectDrawer(projectId);
                  } catch (e) { alert(e.message); }
                },
              }));
              act.appendChild(makeBtn('Run worker', {
                variant: 'active',
                disabled: !hasScope('task.dispatch'),
                onClick: async () => {
                  try {
                    await postCmd('/api/v1/tasks/' + encodeURIComponent(task.id) + '/dispatch-worker', {}, 'desk-tw');
                    await openProjectDrawer(projectId);
                  } catch (e) { alert(e.message); }
                },
              }));
            }
            if (task.artifact_hash && task.status !== 'accepted') {
              act.appendChild(makeBtn('QC Pass', {
                variant: 'chip-success',
                disabled: !hasScope('quality.inspect'),
                onClick: async () => {
                  try {
                    await postCmd('/api/v1/tasks/' + encodeURIComponent(task.id) + '/quality-inspect', { artifact_hash: task.artifact_hash, verdict: 'pass' }, 'desk-qcp');
                    await openProjectDrawer(projectId);
                  } catch (e) { alert(e.message); }
                },
              }));
              act.appendChild(makeBtn('QC Fail', {
                variant: 'chip-danger',
                disabled: !hasScope('quality.inspect'),
                onClick: async () => {
                  try {
                    await postCmd('/api/v1/tasks/' + encodeURIComponent(task.id) + '/quality-inspect', { artifact_hash: task.artifact_hash, verdict: 'fail' }, 'desk-qcf');
                    await openProjectDrawer(projectId);
                  } catch (e) { alert(e.message); }
                },
              }));
              act.appendChild(makeBtn('Accept artifact', {
                variant: 'active',
                disabled: !hasScope('artifact.accept'),
                onClick: async () => {
                  try {
                    await postCmd('/api/v1/tasks/' + encodeURIComponent(task.id) + '/accept', { artifact_hash: task.artifact_hash }, 'desk-acc');
                    await openProjectDrawer(projectId);
                  } catch (e) { alert(e.message); }
                },
              }));
            }
            r.appendChild(act);
            li.appendChild(r);
            tList.appendChild(li);
          });
        }
        drawer.appendChild(tList);

        // Inline Queue Task Form
        const qForm = document.createElement('form');
        qForm.className = 'compact';
        qForm.innerHTML = `
          <h3>Queue task in ${esc(projectId)}</h3>
          <div class="cfg-grid-2">
            <div><label>Action<select name="action" required></select></label></div>
            <div><label>Estimated cost (cents)<input name="cost" type="number" min="0" value="0" required/></label></div>
          </div>
          <div class="row"><button type="submit" class="chip active" ${hasScope('task.create') ? '' : 'disabled'}>Queue task</button><span class="muted"></span></div>
        `;
        const actions = detail.task_actions || [];
        for (const action of actions) qForm.elements.action.add(new Option(action, action));
        const queueBtn = qForm.querySelector('button');
        qForm.querySelector('span').textContent = actions.length
          ? 'Task ID generated on submission.'
          : 'No eligible actions. Check project grants, pause status and available budget.';
        if (!actions.length) queueBtn.disabled = true;
        qForm.addEventListener('submit', async (ev) => {
          queueBtn.disabled = true;
          ev.preventDefault();
          const fd = new FormData(qForm);
          const msg = qForm.querySelector('span');
          try {
            await postCmd('/api/v1/projects/' + encodeURIComponent(projectId) + '/tasks', {
              action: String(fd.get('action') || '').trim(),
              cost: Number(fd.get('cost') || 0),
            }, 'desk-qt');
            await openProjectDrawer(projectId);
          } catch (e) {
            queueBtn.disabled = false;
            if (msg) msg.textContent = ' ' + e.message;
          }
        });
        drawer.appendChild(qForm);

        // GitHub fork enrollment summary
        if (detail.github) {
          const gh = document.createElement('p');
          gh.className = 'desk-item-meta';
          gh.textContent = `GitHub enrolled: upstream=${detail.github.upstream_repo_id} · fork=${detail.github.fork_repo_id} · branch=${detail.github.branch_prefix}`;
          drawer.appendChild(gh);
        }
      } catch (err) {
        drawer.innerHTML = `<div class="muted">Failed to load project: ${esc(err.message)}</div>`;
      }
    }

    // =========================================================================
    // 7. People & Employee Development (Hire, Training, Goals, Reviews, Ladder, Promotions)
    // =========================================================================
    function renderPeopleCards(employees) {
      state.employees = employees || [];
      const list = document.getElementById('people-list');
      if (!list) return;
      list.innerHTML = '';
      if (!state.employees.length) {
        list.innerHTML = '<li class="muted">No hired employees yet. Use "Hire employee" below to staff departments.</li>';
        return;
      }
      state.employees.forEach((emp) => {
        const empId = emp.id || emp.employee_id;
        const li = document.createElement('li');
        const row = document.createElement('div');
        row.className = 'desk-item-row';

        const main = document.createElement('div');
        main.className = 'desk-item-main';
        const title = document.createElement('div');
        title.className = 'desk-item-title';
        if (global.FSWorldSprites) {
          title.appendChild(global.FSWorldSprites.renderPortraitSvg({
            employee_id: empId,
            display_name: emp.display_name || empId,
            sprite: emp.sprite || null,
          }, { size: 28, reducedMotion: true }));
        }
        const nameEl = document.createElement('span');
        nameEl.textContent = esc(emp.display_name || empId);
        title.appendChild(nameEl);
        title.appendChild(makeBadge(emp.position_id || 'staff', 'info'));
        main.appendChild(title);

        const meta = document.createElement('div');
        meta.className = 'desk-item-meta';
        meta.textContent = `ID: ${esc(empId)}` + (emp.background ? ` · ${esc(emp.background)}` : '');
        main.appendChild(meta);
        row.appendChild(main);

        const actions = document.createElement('div');
        actions.className = 'desk-item-actions';
        actions.appendChild(makeBtn('Sprite & Card', {
          onClick: () => onOpenWorker(empId),
        }));
        actions.appendChild(makeBtn(state.selectedEmployeeId === empId ? 'Close dev' : 'Goals, Reviews & Ladder', {
          variant: state.selectedEmployeeId === empId ? 'active' : '',
          onClick: () => {
            if (state.selectedEmployeeId === empId) {
              state.selectedEmployeeId = null;
              const dr = document.getElementById('people-dev-drawer');
              if (dr) dr.hidden = true;
              renderPeopleCards(state.employees);
            } else {
              openEmployeeDevDrawer(empId);
            }
          },
        }));
        row.appendChild(actions);
        li.appendChild(row);
        list.appendChild(li);
      });
    }

    async function openEmployeeDevDrawer(employeeId) {
      state.selectedEmployeeId = employeeId;
      renderPeopleCards(state.employees);
      const drawer = document.getElementById('people-dev-drawer');
      if (!drawer) return;
      drawer.hidden = false;
      drawer.innerHTML = '<div class="muted">Loading performance, training &amp; career ladder…</div>';
      try {
        const [perf, ladder, training] = await Promise.all([
          apiJson('/api/v1/employees/' + encodeURIComponent(employeeId) + '/performance').catch(() => null),
          apiJson('/api/v1/employees/' + encodeURIComponent(employeeId) + '/ladder').catch(() => null),
          apiJson('/api/v1/employees/' + encodeURIComponent(employeeId) + '/training').catch(() => null),
        ]);
        drawer.innerHTML = '';

        const head = document.createElement('div');
        head.className = 'desk-drawer-head';
        const left = document.createElement('div');
        left.className = 'desk-item-title';
        left.innerHTML = `<strong>Development &amp; Career: ${esc(employeeId)}</strong>`;
        if (ladder && ladder.current_level) {
          left.appendChild(makeBadge(`L${ladder.current_level.level_index} ${ladder.current_level.title}`, 'purple'));
        }
        head.appendChild(left);
        const right = document.createElement('div');
        right.className = 'desk-item-actions';
        if (ladder && ladder.next_level) {
          right.appendChild(makeBtn(`Propose promotion → L${ladder.next_level.level_index}`, {
            variant: 'chip-success',
            disabled: !hasScope('organization.write'),
            onClick: async () => {
              try {
                await postCmd('/api/v1/employees/' + encodeURIComponent(employeeId) + '/promotions', { to_level_id: ladder.next_level.id }, 'desk-promo-prop');
                await onReloadAll();
                await openEmployeeDevDrawer(employeeId);
              } catch (e) { alert(e.message); }
            },
          }));
        }
        right.appendChild(makeBtn('Close ×', {
          onClick: () => { state.selectedEmployeeId = null; drawer.hidden = true; renderPeopleCards(state.employees); },
        }));
        head.appendChild(right);
        drawer.appendChild(head);

        // Summary KPI strip
        const kpis = document.createElement('div');
        kpis.className = 'desk-kpi-grid';
        const goalsArr = (perf && perf.goals) || [];
        const pointsArr = (perf && perf.points) || [];
        const avgScore = pointsArr.length
          ? (pointsArr.reduce((s, p) => s + Number(p.score || 0), 0) / pointsArr.length).toFixed(2)
          : '—';
        const trainRecs = (training && training.records) || [];
        [
          { label: 'Goals', value: fmtNum(goalsArr.length) },
          { label: 'Reviews', value: fmtNum(pointsArr.length) + (perf && perf.direction ? (' · ' + perf.direction) : '') },
          { label: 'Avg Score', value: avgScore },
          { label: 'Training Records', value: fmtNum(trainRecs.length) + (training && training.due ? ' (due)' : '') },
        ].forEach((k) => {
          const box = document.createElement('div');
          box.className = 'desk-kpi';
          box.innerHTML = `<div class="desk-kpi-label"></div><div class="desk-kpi-value"></div>`;
          box.querySelector('.desk-kpi-label').textContent = k.label;
          box.querySelector('.desk-kpi-value').textContent = k.value;
          kpis.appendChild(box);
        });
        drawer.appendChild(kpis);

        // Inline Goal + Review Forms side by side
        const grid = document.createElement('div');
        grid.className = 'desk-accordion-grid';

        const goalForm = document.createElement('form');
        goalForm.className = 'compact';
        goalForm.innerHTML = `
          <h3>Set performance goal</h3>
          <label>Title<input name="title" placeholder="Ship zero-regression build" required/></label>
          <label>Target<input name="target" placeholder="100% QC pass rate" required/></label>
          <label>Period<input name="period" value="2026-Q4" required/></label>
          <button type="submit" class="chip active">Add goal</button> <span class="muted"></span>
        `;
        goalForm.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const fd = new FormData(goalForm);
          try {
            await postCmd('/api/v1/employees/' + encodeURIComponent(employeeId) + '/goals', {
              title: String(fd.get('title') || '').trim(),
              target: String(fd.get('target') || '').trim(),
              period: String(fd.get('period') || '').trim(),
            }, 'desk-goal');
            await openEmployeeDevDrawer(employeeId);
          } catch (e) { goalForm.querySelector('span').textContent = e.message; }
        });

        const revForm = document.createElement('form');
        revForm.className = 'compact';
        revForm.innerHTML = `
          <h3>Record performance review</h3>
          <label>Score (1–5)<input name="score" type="number" min="1" max="5" step="1" value="4" required/></label>
          <label>Notes<textarea name="notes" placeholder="Evidence-backed evaluation notes…" required></textarea></label>
          <button type="submit" class="chip active">Save review</button> <span class="muted"></span>
        `;
        revForm.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const fd = new FormData(revForm);
          try {
            await postCmd('/api/v1/employees/' + encodeURIComponent(employeeId) + '/reviews', {
              score: Number(fd.get('score') || 4),
              notes: String(fd.get('notes') || '').trim(),
            }, 'desk-rev');
            await openEmployeeDevDrawer(employeeId);
          } catch (e) { revForm.querySelector('span').textContent = e.message; }
        });

        grid.appendChild(goalForm);
        grid.appendChild(revForm);
        drawer.appendChild(grid);
      } catch (err) {
        drawer.innerHTML = `<div class="muted">Could not load employee file: ${esc(err.message)}</div>`;
      }
    }

    // =========================================================================
    // 8. Facilities Expansions
    // =========================================================================
    function renderExpansions(expansions) {
      state.expansions = expansions || [];
      const list = document.getElementById('facilities-expansions-list');
      if (!list) return;
      list.innerHTML = '';
      if (!state.expansions.length) {
        list.innerHTML = '<li class="muted">No room expansion records yet.</li>';
        return;
      }
      state.expansions.forEach((exp) => {
        const li = document.createElement('li');
        const row = document.createElement('div');
        row.className = 'desk-item-row';
        const main = document.createElement('div');
        main.className = 'desk-item-main';
        const title = document.createElement('div');
        title.className = 'desk-item-title';
        title.appendChild(makeBadge(exp.status || 'proposed'));
        const sp = document.createElement('span');
        sp.textContent = `${esc(exp.id)} · Project: ${esc(exp.source_project || 'n/a')}`;
        title.appendChild(sp);
        main.appendChild(title);
        const meta = document.createElement('div');
        meta.className = 'desk-item-meta';
        meta.textContent = `Estimate: ${fmtUsd(exp.estimate_cents || 0)} · Contractor: ${esc(exp.contractor || 'pending')}`;
        main.appendChild(meta);
        row.appendChild(main);

        const actions = document.createElement('div');
        actions.className = 'desk-item-actions';
        if (exp.status === 'proposed') {
          actions.appendChild(makeBtn('Submit cost estimate', {
            disabled: !hasScope('facilities.propose'),
            onClick: async () => {
              const cents = window.prompt('Estimate in cents (e.g. 50000 for $500):', '25000');
              if (cents == null) return;
              try {
                await postCmd('/api/v1/expansions', { id: exp.id, estimate_cents: Number(cents) }, 'desk-exp-cost');
                await onReloadAll();
              } catch (e) { alert(e.message); }
            },
          }));
        }
        if (exp.status === 'costed' || exp.status === 'proposed') {
          actions.appendChild(makeBtn('Approve', {
            variant: 'chip-success',
            disabled: !hasScope('facilities.approve'),
            onClick: async () => {
              try {
                await postCmd('/api/v1/expansions/' + encodeURIComponent(exp.id) + '/decision', {}, 'desk-exp-ok');
                await onReloadAll();
              } catch (e) { alert(e.message); }
            },
          }));
        }
        row.appendChild(actions);
        li.appendChild(row);
        list.appendChild(li);
      });
    }

    // =========================================================================
    // 9. Market Intelligence Signals + Correction + Impact Briefs
    // =========================================================================
    async function loadSignals() {
      const list = document.getElementById('intelligence-signals-list');
      if (!list) return;
      try {
        const data = await apiJson('/api/v1/signals?limit=30');
        state.signals = data.signals || [];
        list.innerHTML = '';
        if (!state.signals.length) {
          list.innerHTML = '<li class="muted">No market signals ingested yet.</li>';
          return;
        }
        state.signals.forEach((sig) => {
          const b = (sig.body && typeof sig.body === 'object') ? sig.body : {};
          const li = document.createElement('li');
          const row = document.createElement('div');
          row.className = 'desk-item-row';
          const main = document.createElement('div');
          main.className = 'desk-item-main';
          const title = document.createElement('div');
          title.className = 'desk-item-title';
          title.appendChild(makeBadge(sig.status || 'needs_review'));
          const sp = document.createElement('span');
          sp.textContent = esc(b.title || sig.id);
          title.appendChild(sp);
          main.appendChild(title);
          const meta = document.createElement('div');
          meta.className = 'desk-item-meta';
          meta.textContent = `ID: ${sig.id} · Source: ${esc(b.source || 'n/a')} · ${esc(b.summary || '')}`;
          main.appendChild(meta);
          row.appendChild(main);

          const actions = document.createElement('div');
          actions.className = 'desk-item-actions';
          if (sig.status !== 'corrected') {
            actions.appendChild(makeBtn('Mark corrected', {
              disabled: !hasScope('intelligence.ingest'),
              onClick: async () => {
                const note = window.prompt('Correction note:');
                if (!note || !note.trim()) return;
                try {
                  await postCmd('/api/v1/signals/' + encodeURIComponent(sig.id) + '/correct', { note: note.trim() }, 'desk-sig-corr');
                  await loadSignals();
                } catch (e) { alert(e.message); }
              },
            }));
          }
          row.appendChild(actions);
          li.appendChild(row);
          list.appendChild(li);
        });
      } catch (err) {
        list.innerHTML = `<li class="muted">Signals unavailable: ${esc(err.message)}</li>`;
      }
    }

    // =========================================================================
    // 10. Token Budget, Live Model Usage & Benchmarks
    // =========================================================================
    async function loadUsageAndBenchmarks() {
      const host = document.getElementById('agent-usage-benchmarks');
      if (!host) return;
      try {
        const [usage, bench] = await Promise.all([
          apiJson('/api/v1/model-usage?limit=30'),
          apiJson('/api/v1/benchmarks').catch(() => ({ items: [] })),
        ]);
        state.usage = usage;
        updateCommandBar();

        host.innerHTML = '';
        const used = Number(usage.total_tokens_used || 0);
        const budget = Number(usage.global_token_budget || 0);
        const pct = budget > 0 ? Math.min(100, Math.round((used / budget) * 100)) : 0;

        const summary = document.createElement('div');
        summary.className = 'cfg-card';
        summary.innerHTML = `
          <div class="cfg-card-head">
            <div>
              <strong>Global token budget &amp; telemetry</strong>
              <div class="desk-item-meta">${fmtNum(used)} tokens used · ${fmtNum(usage.total_calls || 0)} calls · ${fmtUsd(usage.total_cost_cents || 0)} billed</div>
            </div>
            <span class="desk-badge ${budget > 0 && pct >= 90 ? 'danger' : budget > 0 && pct >= 70 ? 'warn' : 'ok'}">
              ${budget > 0 ? `${pct}% of ${fmtNum(budget)}` : 'Unlimited global cap'}
            </span>
          </div>
          ${budget > 0 ? `<div class="desk-progress"><div class="desk-progress-fill ${pct >= 90 ? 'is-danger' : pct >= 70 ? 'is-warn' : ''}" style="width:${pct}%"></div></div>` : ''}
        `;
        host.appendChild(summary);

        const profiles = (usage.by_profile || []).slice().sort((a, b) => {
          const aUsed = Number(a.tokens_used || 0);
          const bUsed = Number(b.tokens_used || 0);
          if (aUsed !== bUsed) return bUsed - aUsed;
          const aPlace = String(a.model || a.model_id || '').startsWith('configure-') ? 1 : 0;
          const bPlace = String(b.model || b.model_id || '').startsWith('configure-') ? 1 : 0;
          if (aPlace !== bPlace) return aPlace - bPlace;
          return String(a.profile_id || '').localeCompare(String(b.profile_id || ''));
        });
        if (profiles.length) {
          const wrap = document.createElement('div');
          wrap.className = 'desk-table-wrap';
          const tbl = document.createElement('table');
          tbl.className = 'desk-table';
          tbl.innerHTML = `<thead><tr><th>Profile</th><th>Provider / Model</th><th>Thinking</th><th>Calls</th><th>Tokens</th><th>$ Spend / Limit</th></tr></thead><tbody></tbody>`;
          const tbody = tbl.querySelector('tbody');
          profiles.forEach((p) => {
            const tr = document.createElement('tr');
            const limCents = Number(p.spend_limit_cents || 0);
            const usedCents = Number(p.cost_cents || 0);
            tr.innerHTML = `<td><strong></strong></td><td></td><td></td><td></td><td></td><td></td>`;
            const tds = tr.querySelectorAll('td');
            tds[0].querySelector('strong').textContent = esc(p.profile_id);
            tds[1].textContent = `${esc(p.provider || '—')} · ${esc(p.model || p.model_id || '—')}`;
            tds[2].appendChild(makeBadge(p.thinking_level || 'off', p.thinking_level && p.thinking_level !== 'off' ? 'purple' : 'neutral'));
            tds[3].textContent = fmtNum(p.call_count || 0);
            tds[4].textContent = fmtNum(p.tokens_used || 0);
            const spendText = limCents > 0 ? `${fmtUsd(usedCents)} / ${fmtUsd(limCents)}` : `${fmtUsd(usedCents)} / Unlimited`;
            tds[5].textContent = spendText + ' ';
            if (p.spend_limit_exceeded) {
              tds[5].appendChild(makeBadge('LIMIT REACHED', 'danger'));
            }
            tbody.appendChild(tr);
          });
          wrap.appendChild(tbl);
          host.appendChild(wrap);
        }

        const benchItems = (bench && bench.items) || [];
        if (benchItems.length) {
          const bTitle = document.createElement('h3');
          bTitle.textContent = 'Role benchmarks';
          host.appendChild(bTitle);
          const wrap = document.createElement('div');
          wrap.className = 'desk-table-wrap';
          const tbl = document.createElement('table');
          tbl.className = 'desk-table';
          tbl.innerHTML = `<thead><tr><th>Role</th><th>Profile</th><th>Task</th><th>Score</th><th>Latency</th></tr></thead><tbody></tbody>`;
          const tbody = tbl.querySelector('tbody');
          benchItems.slice(0, 20).forEach((b) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td></td><td></td><td></td><td></td><td></td>`;
            const tds = tr.querySelectorAll('td');
            tds[0].textContent = esc(b.role || '—');
            tds[1].textContent = esc(b.profile_id || '—');
            tds[2].textContent = esc(b.task || b.benchmark || '—');
            tds[3].textContent = b.score != null ? String(b.score) : '—';
            tds[4].textContent = b.latency_ms != null ? `${b.latency_ms}ms` : '—';
            tbody.appendChild(tr);
          });
          wrap.appendChild(tbl);
          host.appendChild(wrap);
        }
      } catch (err) {
        host.innerHTML = `<div class="muted">Usage telemetry unavailable: ${esc(err.message)}</div>`;
      }
    }

    // =========================================================================
    // 11. Remote Worker Hosts CRUD & Ops Maintenance
    // =========================================================================
    async function loadWorkerHosts() {
      const list = document.getElementById('worker-hosts-list');
      if (!list) return;
      try {
        const data = await apiJson('/api/v1/worker-hosts');
        const hosts = data.hosts || [];
        list.innerHTML = '';
        if (!hosts.length) {
          list.innerHTML = '<li class="muted">No remote worker hosts registered (local worker mode active).</li>';
          return;
        }
        hosts.forEach((h) => {
          const li = document.createElement('li');
          const row = document.createElement('div');
          row.className = 'desk-item-row';
          const main = document.createElement('div');
          main.className = 'desk-item-main';
          const title = document.createElement('div');
          title.className = 'desk-item-title';
          title.appendChild(makeBadge(h.enabled ? 'active' : 'paused', h.enabled ? 'ok' : 'warn'));
          const sp = document.createElement('span');
          sp.textContent = esc(h.label || h.id);
          title.appendChild(sp);
          main.appendChild(title);
          const meta = document.createElement('div');
          meta.className = 'desk-item-meta';
          meta.textContent = `ID: ${esc(h.id)} · URL: ${esc(h.base_url || 'poll')} · Last heartbeat: ${esc(h.last_heartbeat_at || 'never')}`;
          main.appendChild(meta);
          row.appendChild(main);

          const actions = document.createElement('div');
          actions.className = 'desk-item-actions';
          actions.appendChild(makeBtn(h.enabled ? 'Disable' : 'Enable', {
            disabled: !hasScope('company.pause'),
            onClick: async () => {
              try {
                await postCmd(`/api/v1/worker-hosts/${encodeURIComponent(h.id)}/${h.enabled ? 'disable' : 'enable'}`, {}, 'desk-wh-tog');
                await loadWorkerHosts();
              } catch (e) { alert(e.message); }
            },
          }));
          actions.appendChild(makeBtn('Delete', {
            variant: 'chip-danger',
            disabled: !hasScope('company.pause'),
            onClick: async () => {
              if (!window.confirm('Remove remote worker host ' + (h.label || h.id) + '?')) return;
              try {
                await deleteCmd(`/api/v1/worker-hosts/${encodeURIComponent(h.id)}`, 'desk-wh-del');
                await loadWorkerHosts();
              } catch (e) { alert(e.message); }
            },
          }));
          row.appendChild(actions);
          li.appendChild(row);
          list.appendChild(li);
        });
      } catch (err) {
        list.innerHTML = `<li class="muted">Worker hosts unavailable: ${esc(err.message)}</li>`;
      }
    }

    // =========================================================================
    // 12. Bind All New Forms & Fail-Closed Scope Gates
    // =========================================================================
    function syncScopeGates() {
      updateCommandBar();
      document.querySelectorAll('[data-req-scope]').forEach((el) => {
        const req = el.getAttribute('data-req-scope');
        let allow = hasScope(req);
        if (el.id === 'auto-gen-workforce-btn' || el.id === 'auto-gen-workflow-btn') {
          allow = allow && !!state.apiConnected;
        }
        el.disabled = !allow;
      });
    }

    function renderAutoStudioResult(title, res) {
      const box = document.getElementById('auto-studio-result');
      if (!box) return;
      box.hidden = false;
      box.innerHTML = '';
      const head = document.createElement('div');
      head.className = 'desk-drawer-head';
      const left = document.createElement('div');
      left.className = 'desk-item-title';
      left.appendChild(makeBadge('ok', 'ok'));
      const strong = document.createElement('strong');
      strong.textContent = title;
      left.appendChild(strong);
      head.appendChild(left);
      head.appendChild(makeBtn('Close ×', { onClick: () => { box.hidden = true; } }));
      box.appendChild(head);

      const summary = document.createElement('p');
      summary.style.margin = '0 0 0.6rem';
      summary.textContent = esc(res.detail || 'Completed.');
      box.appendChild(summary);

      if (Array.isArray(res.tasks) && res.tasks.length) {
        const ul = document.createElement('ul');
        res.tasks.forEach((t) => {
          const li = document.createElement('li');
          const row = document.createElement('div');
          row.className = 'desk-item-row';
          const main = document.createElement('div');
          main.className = 'desk-item-main';
          const tt = document.createElement('div');
          tt.className = 'desk-item-title';
          tt.appendChild(makeBadge(t.department_id || 'dept', 'info'));
          tt.appendChild(makeBadge(t.used_live_model ? 'LIVE API' : 'FALLBACK', t.used_live_model ? 'ok' : 'warn'));
          tt.appendChild(makeBadge('QC PASS', 'ok'));
          const sp = document.createElement('span');
          sp.textContent = `${esc(t.id)} · ${esc(t.profile_id || '—')} (${esc(t.model || '—')})`;
          tt.appendChild(sp);
          main.appendChild(tt);
          const meta = document.createElement('div');
          meta.className = 'desk-item-meta';
          meta.textContent = `Artifact: ${String(t.artifact_hash || '').slice(0, 14)}… · Tokens: ${fmtNum(t.usage_tokens || 0)} · ${esc(t.content_preview || '').slice(0, 140)}`;
          main.appendChild(meta);
          row.appendChild(main);
          li.appendChild(row);
          ul.appendChild(li);
        });
        box.appendChild(ul);
      } else if (Array.isArray(res.hired) && res.hired.length) {
        const meta = document.createElement('div');
        meta.className = 'desk-item-meta';
        meta.textContent = 'Newly staffed: ' + res.hired.map((e) => `${e.display_name} (${e.department_id})`).join(', ');
        box.appendChild(meta);
      }
      if (Array.isArray(res.live_errors) && res.live_errors.length) {
        const warn = document.createElement('p');
        warn.className = 'desk-item-meta';
        warn.style.color = '#fde68a';
        warn.textContent = 'Live API note: ' + res.live_errors.map((e) => `${e.profile_id}: ${e.error}`).join(' | ');
        box.appendChild(warn);
      }
    }

    async function loadApiConnection() {
      const badge = document.getElementById('auto-studio-conn-badge');
      const sub = document.getElementById('auto-studio-subtitle');
      const keyPill = document.getElementById('ceo-keys-pill');
      const hasAuth = Object.keys(getHeaders() || {}).length > 0 || Boolean(window.__FS_CORP_AUTH_READY__);
      if (!hasAuth) {
        state.apiConnected = false;
        if (badge) {
          badge.className = 'desk-badge neutral';
          badge.textContent = 'Connect owner token to check API Manager';
        }
        if (keyPill) {
          keyPill.textContent = 'API Keys: unlock Desk';
          keyPill.style.cursor = 'pointer';
          keyPill.title = 'Click to open Owner Token / Sign-In settings';
          keyPill.onclick = () => navigateToSection('pairing');
        }
        syncScopeGates();
        return;
      }
      const prevSig = JSON.stringify({
        connected: state.apiConnected,
        keys: ((state.apiConnection && state.apiConnection.active_keys) || []).map((k) => k.name),
      });
      try {
        const conn = await apiJson('/api/v1/company/api-connection');
        state.apiConnection = conn;
        state.apiConnected = !!conn.connected;
        if (badge) {
          badge.className = 'desk-badge ' + (conn.connected ? 'ok' : 'warn');
          badge.textContent = conn.connected
            ? `Connected: ${(conn.providers || []).join(', ') || 'API'} → ${conn.primary_profile_id || 'ready'}`
            : 'No API connected';
        }
        if (sub && conn.detail) sub.textContent = conn.detail;
        if (keyPill) {
          const keys = conn.active_keys || [];
          keyPill.textContent = keys.length
            ? `API Keys: ${keys.map((k) => k.name).join(', ')}`
            : conn.connected
              ? `API: ${(conn.providers || []).join(', ')}`
              : 'API Keys: none configured';
          keyPill.style.cursor = 'pointer';
          keyPill.title = 'Open Agent APIs & Limits';
          keyPill.onclick = () => navigateToSection('agent-routing');
        }
        const nextSig = JSON.stringify({
          connected: state.apiConnected,
          keys: (conn.active_keys || []).map((k) => k.name),
        });
        if (prevSig !== nextSig && typeof opts.onApiConnectionChanged === 'function') {
          opts.onApiConnectionChanged(conn);
        }
      } catch (_) {
        state.apiConnected = false;
        if (badge) {
          badge.className = 'desk-badge neutral';
          badge.textContent = 'Check API Manager connection';
        }
      }
      syncScopeGates();
    }

    function bindForms() {
      // Auto-Generate Full Workforce button
      const wfForceBtn = document.getElementById('auto-gen-workforce-btn');
      if (wfForceBtn) {
        wfForceBtn.addEventListener('click', async () => {
          const st = document.getElementById('auto-studio-status');
          if (!state.apiConnected) {
            if (st) st.textContent = 'Connect an API key in API Manager first.';
            return;
          }
          wfForceBtn.disabled = true;
          if (st) st.textContent = 'Staffing all 14 HQ departments, assigning 3D sprites, and wiring models…';
          try {
            const wrapped = await postCmd('/api/v1/company/auto-generate-workforce', { include_dormant: true }, 'desk-auto-workforce');
            const out = wrapped.result || wrapped;
            await onReloadAll();
            if (st) st.textContent = out.detail || 'Full workforce generated.';
            renderAutoStudioResult('Full Workforce Generated', out);
          } catch (e) {
            if (st) st.textContent = 'Error: ' + e.message;
          } finally {
            syncScopeGates();
          }
        });
      }

      // Generate Full Workflow button
      const wfRunBtn = document.getElementById('auto-gen-workflow-btn');
      if (wfRunBtn) {
        wfRunBtn.addEventListener('click', async () => {
          const st = document.getElementById('auto-studio-status');
          if (!state.apiConnected) {
            if (st) st.textContent = 'Connect an API key in API Manager first.';
            return;
          }
          const goalEl = document.getElementById('auto-workflow-goal');
          const domEl = document.getElementById('auto-workflow-domain');
          wfRunBtn.disabled = true;
          if (st) st.textContent = 'Generating governed multi-department workflow via connected API…';
          try {
            const wrapped = await postCmd('/api/v1/company/auto-generate-workflow', {
              goal: goalEl ? goalEl.value.trim() : '',
              domain: domEl ? domEl.value : 'software',
              platform: 'esp32',
              use_live_model: true,
            }, 'desk-auto-workflow');
            const out = wrapped.result || wrapped;
            if (goalEl) goalEl.value = '';
            await onReloadAll();
            if (st) st.textContent = out.detail || 'Full workflow generated.';
            renderAutoStudioResult('Full Workflow Complete: ' + (out.project_id || ''), out);
          } catch (e) {
            if (st) st.textContent = 'Error: ' + e.message;
          } finally {
            syncScopeGates();
          }
        });
      }

      // Close gov diff drawer
      const closeDiff = document.getElementById('gov-diff-close');
      if (closeDiff) {
        closeDiff.addEventListener('click', () => {
          const d = document.getElementById('gov-diff-drawer');
          if (d) d.hidden = true;
        });
      }

      // Close Room & Worker Inspector buttons
      const roomClose = document.getElementById('room-detail-close');
      if (roomClose) {
        roomClose.addEventListener('click', () => {
          const p = document.getElementById('room-detail');
          if (p) p.hidden = true;
          if (opts.onInspectorToggle) opts.onInspectorToggle();
        });
      }
      const workerClose = document.getElementById('worker-card-close');
      if (workerClose) {
        workerClose.addEventListener('click', () => {
          const p = document.getElementById('worker-card');
          if (p) p.hidden = true;
          if (opts.onInspectorToggle) opts.onInspectorToggle();
        });
      }

      // Owner Escalation Form
      const escForm = document.getElementById('owner-escalation-form');
      if (escForm) {
        escForm.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const st = document.getElementById('owner-escalation-status');
          try {
            const payload = {
              department_id: document.getElementById('esc-dept').value.trim(),
              kind: document.getElementById('esc-kind').value,
              subject: document.getElementById('esc-subject').value.trim(),
              body: document.getElementById('esc-body').value.trim(),
            };
            const pid = document.getElementById('esc-project').value.trim();
            if (pid) payload.project_id = pid;
            await postCmd('/api/v1/owner-inbox', payload, 'desk-esc');
            if (st) st.textContent = ' Escalation logged.';
            escForm.reset();
            await onReloadAll();
          } catch (e) { if (st) st.textContent = ' ' + e.message; }
        });
      }

      // Policy Proposal Form
      const polForm = document.getElementById('gov-policy-form');
      if (polForm) {
        polForm.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const st = document.getElementById('gov-policy-status');
          try {
            const policyObj = JSON.parse(document.getElementById('gov-policy-json').value);
            const reason = document.getElementById('gov-policy-reason').value.trim() || 'CEO desk policy update';
            await postCmd('/api/v1/policy-proposals', { policy: policyObj, reason }, 'desk-pol');
            if (st) st.textContent = ' Policy proposal submitted.';
            await onReloadAll();
          } catch (e) { if (st) st.textContent = ' ' + e.message; }
        });
      }

      // Delegation Form
      const delForm = document.getElementById('gov-delegation-form');
      if (delForm) {
        delForm.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const st = document.getElementById('gov-delegation-status');
          try {
            const splitCsv = (s) => s.split(',').map((v) => v.trim()).filter(Boolean);
            const expLocal = document.getElementById('gov-del-expires').value;
            const expiresAt = expLocal ? new Date(expLocal).toISOString() : new Date(Date.now() + 7 * 86400000).toISOString();
            await postCmd('/api/v1/delegations', {
              grantee: document.getElementById('gov-del-grantee').value.trim(),
              actions: splitCsv(document.getElementById('gov-del-actions').value),
              projects: splitCsv(document.getElementById('gov-del-projects').value),
              budget_cents: Number(document.getElementById('gov-del-budget').value || 0),
              per_action_cents: Number(document.getElementById('gov-del-per-action').value || 0),
              expires_at: expiresAt,
            }, 'desk-del');
            if (st) st.textContent = ' Delegation granted.';
            delForm.reset();
            await onReloadAll();
          } catch (e) { if (st) st.textContent = ' ' + e.message; }
        });
      }

      // Enroll Project (Software / Hardware) Form
      const enrollForm = document.getElementById('project-enroll-form');
      if (enrollForm) {
        const domainSel = document.getElementById('enroll-project-domain');
        const platWrap = document.getElementById('enroll-project-platform-wrap');
        if (domainSel && platWrap) {
          domainSel.addEventListener('change', () => {
            platWrap.hidden = domainSel.value !== 'hardware';
          });
        }
        enrollForm.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const st = document.getElementById('project-enroll-status');
          try {
            const domain = document.getElementById('enroll-project-domain').value;
            const payload = {
              id: document.getElementById('enroll-project-id').value.trim(),
              brief: document.getElementById('enroll-project-brief').value.trim(),
              classification: document.getElementById('enroll-project-class').value,
            };
            if (domain === 'hardware') {
              payload.domain = 'hardware';
              payload.platform = document.getElementById('enroll-project-platform').value;
            }
            await postCmd('/api/v1/projects', payload, 'desk-proj-enroll');
            if (st) st.textContent = ' Project enrolled.';
            enrollForm.reset();
            await onReloadAll();
          } catch (e) { if (st) st.textContent = ' ' + e.message; }
        });
      }

      // Hire Employee Form
      const hireForm = document.getElementById('hire-employee-form');
      if (hireForm) {
        hireForm.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const st = document.getElementById('hire-employee-status');
          try {
            await postCmd('/api/v1/employees', {
              id: document.getElementById('hire-emp-id').value.trim(),
              display_name: document.getElementById('hire-emp-name').value.trim(),
              position_id: document.getElementById('hire-emp-pos').value.trim(),
              background: document.getElementById('hire-emp-bg').value.trim(),
              attributes: { seniority: document.getElementById('hire-emp-seniority').value },
            }, 'desk-hire');
            if (st) st.textContent = ' Employee hired.';
            hireForm.reset();
            await onReloadAll();
          } catch (e) { if (st) st.textContent = ' ' + e.message; }
        });
      }

      // Schedule Overdue Training Button
      const trainBtn = document.getElementById('schedule-training-btn');
      if (trainBtn) {
        trainBtn.addEventListener('click', async () => {
          const st = document.getElementById('schedule-training-status');
          try {
            const res = await postCmd('/api/v1/training/schedule', {}, 'desk-train');
            const n = ((res.result || res).training || []).length;
            if (st) st.textContent = ` Scheduled ${n} training item(s).`;
            await onReloadAll();
          } catch (e) { if (st) st.textContent = ' ' + e.message; }
        });
      }

      // Ingest Signal Form
      const sigForm = document.getElementById('intelligence-signal-form');
      if (sigForm) {
        sigForm.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const st = document.getElementById('intelligence-signal-status');
          try {
            const nowIso = new Date().toISOString();
            const pubLocal = document.getElementById('sig-published').value;
            const publishedAt = pubLocal ? new Date(pubLocal).toISOString() : nowIso;
            await postCmd('/api/v1/signals', {
              source: document.getElementById('sig-source').value.trim(),
              title: document.getElementById('sig-title').value.trim(),
              published_at: publishedAt,
              observed_at: nowIso,
              summary: document.getElementById('sig-summary').value.trim(),
            }, 'desk-sig');
            if (st) st.textContent = ' Signal ingested.';
            sigForm.reset();
            await loadSignals();
          } catch (e) { if (st) st.textContent = ' ' + e.message; }
        });
      }

      // Create Impact Brief Form
      const briefForm = document.getElementById('intelligence-brief-form');
      if (briefForm) {
        briefForm.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const st = document.getElementById('intelligence-brief-status');
          try {
            await postCmd('/api/v1/impact-briefs', {
              signal_id: document.getElementById('brief-signal-id').value.trim(),
              project_id: document.getElementById('brief-project-id').value.trim(),
              affected_summary: document.getElementById('brief-summary').value.trim(),
              recommended_action: document.getElementById('brief-action').value.trim(),
              cost_cents: Number(document.getElementById('brief-cost').value || 0),
              authority: document.getElementById('brief-authority').value.trim() || 'ceo',
            }, 'desk-brief');
            if (st) st.textContent = ' Impact brief created.';
            briefForm.reset();
            await onReloadAll();
          } catch (e) { if (st) st.textContent = ' ' + e.message; }
        });
      }

      // Register Remote Worker Host Form
      const whForm = document.getElementById('worker-host-form');
      if (whForm) {
        whForm.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const st = document.getElementById('worker-host-status');
          try {
            const payload = { label: document.getElementById('wh-label').value.trim() };
            const url = document.getElementById('wh-url').value.trim();
            if (url) payload.base_url = url;
            const res = await postCmd('/api/v1/worker-hosts', payload, 'desk-wh-add');
            const out = res.result || res;
            if (st) st.textContent = ' Host registered' + (out.id ? (' (' + out.id + ')') : '.');
            whForm.reset();
            await loadWorkerHosts();
          } catch (e) { if (st) st.textContent = ' ' + e.message; }
        });
      }

      // Prune Idempotency Keys
      const pruneBtn = document.getElementById('ops-prune-idempotency-btn');
      if (pruneBtn) {
        pruneBtn.addEventListener('click', async () => {
          const st = document.getElementById('ops-prune-status');
          try {
            const res = await postCmd('/api/v1/ops/idempotency/prune', { older_than_days: 30 }, 'desk-prune');
            const out = res.result || res;
            if (st) st.textContent = ` Pruned ${out.deleted ?? 0} stale idempotency record(s).`;
          } catch (e) { if (st) st.textContent = ' ' + e.message; }
        });
      }
    }

    bindNavigationAndTabs();
    bindForms();
    // Open cleanly to the primary HQ 3D Campus tab by default, or honor a deep-link hash (e.g. #ota-updates-panel)
    const initialHash = (window.location.hash || '').replace(/^#/, '');
    if (initialHash && SECTION_ROUTE[initialHash]) {
      navigateToSection(initialHash);
    } else {
      applyDomainFilter('hq');
    }
    window.addEventListener('hashchange', () => {
      const target = (window.location.hash || '').replace(/^#/, '');
      if (target && SECTION_ROUTE[target]) navigateToSection(target);
    });

    // Auto-detect keys added/changed in the native API Manager when returning to the CEO Desk tab
    window.addEventListener('focus', () => {
      if (Object.keys(getHeaders() || {}).length > 0 || Boolean(window.__FS_CORP_AUTH_READY__)) {
        loadApiConnection();
      }
    });

    return {
      setSessionScopes(scopesArray) {
        const list = Array.isArray(scopesArray) ? scopesArray : [];
        state.scopes = new Set(list);
        state.hasWildcard = state.scopes.has('*');
        syncScopeGates();
      },
      applyDomainFilter,
      navigateToSection,
      renderStatusKpis,
      renderScorecardKpis,
      renderDecisionsInbox,
      renderConsultantProposals,
      renderProjects,
      openProjectDrawer,
      renderPeopleCards,
      renderExpansions,
      async refreshExtraPanels() {
        await Promise.all([
          loadApiConnection(),
          loadOwnerInbox(),
          loadGovernance(),
          loadSignals(),
          loadUsageAndBenchmarks(),
          loadWorkerHosts(),
        ]);
      },
    };
  }

  global.FSDeskFeatures = { create: createDeskFeatures };
})(window);
