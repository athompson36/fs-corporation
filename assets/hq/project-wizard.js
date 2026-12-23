/* Guided 5-Step Project & Proposal Wizard.
 * Replaces multi-page manual setup with a single linear, fail-closed flow:
 * 1. Basics & Repo -> 2. Dependencies Preflight -> 3. Team Budgets ->
 * 4. Tasks & Handoffs -> 5. Review & Atomic Launch.
 */
(function (global) {
  'use strict';

  function slugify(raw) {
    return String(raw || '')
      .trim()
      .toLowerCase()
      .replace(/[^a-z0-9_-]+/g, '-')
      .replace(/^[-_]+|[-_]+$/g, '')
      .slice(0, 64);
  }

  function createProjectWizard(opts) {
    const getHeaders = opts.getHeaders || (() => ({}));
    const onLaunched = opts.onLaunched || (() => {});
    const onViewProject = opts.onViewProject || null;
    const onKickoffBoardroom = opts.onKickoffBoardroom || (() => {});

    const el = (id) => document.getElementById(id);
    const modal = el('project-wizard-modal');
    if (!modal) return { open: () => {}, setContext: () => {}, setWrite: () => {} };

    const state = {
      step: 1,
      writable: false,
      departments: [],
      localRepos: [],
      githubRepos: [],
      idTouched: false,
      draft: {
        title: '',
        project_id: '',
        domain: 'software',
        platform: 'esp32',
        classification: 'internal',
        brief: '',
        acceptance_criteria:
          'All unit tests pass, verification evidence is recorded, and independent Quality Control approves the deliverable.',
        due_days: 7,
        auto_activate_departments: true,
        auto_add_policy_grant: true,
        auto_staff_vacant_heads: true,
        auto_wire_models: true,
        auto_certify_onboarding: true,
        start_workers: true,
        repo_source: '',
        repo_key: '',
        repo_name: '',
        repo_deps_count: 0,
        repo_dept: '',
        department_budgets: { engineering: 500, quality: 200 },
        tasks: [],
      },
      preflight: null,
      launching: false,
      launchedResult: null,
    };

    function resetDraft() {
      state.step = 1;
      state.idTouched = false;
      state.preflight = null;
      state.launching = false;
      state.launchedResult = null;
      state.draft = {
        title: '',
        project_id: '',
        domain: 'software',
        platform: 'esp32',
        classification: 'internal',
        brief: '',
        acceptance_criteria:
          'All unit tests pass, verification evidence is recorded, and independent Quality Control approves the deliverable.',
        due_days: 7,
        auto_activate_departments: true,
        auto_add_policy_grant: true,
        auto_staff_vacant_heads: true,
        auto_wire_models: true,
        auto_certify_onboarding: true,
        start_workers: true,
        repo_source: '',
        repo_key: '',
        repo_name: '',
        repo_deps_count: 0,
        repo_dept: '',
        department_budgets: { engineering: 500, quality: 200 },
        tasks: [
          {
            key: 'task-1',
            department_id: 'engineering',
            title: 'Core implementation & unit tests',
            brief: 'Implement the requested functionality with targeted failure-mode unit tests.',
            acceptance_criteria: 'Unit tests pass with zero regressions and clean diff.',
            depends_on: [],
          },
          {
            key: 'task-2',
            department_id: 'quality',
            title: 'Independent Quality Control inspection',
            brief: 'Verify deliverable against acceptance criteria before owner approval.',
            acceptance_criteria: 'Independent QC verdict recorded as pass.',
            depends_on: ['task-1'],
          },
        ],
      };
    }

    function buildPayload() {
      const due = new Date();
      due.setDate(due.getDate() + (Number(state.draft.due_days) || 7));
      due.setHours(17, 0, 0, 0);
      const selectedDeptKeys = Object.keys(state.draft.department_budgets || {});
      const resolvedRepoDept =
        (state.draft.repo_dept && selectedDeptKeys.includes(state.draft.repo_dept))
          ? state.draft.repo_dept
          : (selectedDeptKeys.includes('engineering') ? 'engineering' : (selectedDeptKeys[0] || 'engineering'));
      const repo =
        state.draft.repo_source && state.draft.repo_key
          ? {
              source: state.draft.repo_source,
              key: state.draft.repo_key,
              department_id: resolvedRepoDept,
              mode: 'proposal',
              budget: Math.max(100, Number(state.draft.department_budgets[resolvedRepoDept] || 100)),
            }
          : null;
      return {
        title: state.draft.title,
        project_id: state.draft.project_id || slugify(state.draft.title),
        domain: state.draft.domain,
        platform: state.draft.platform,
        classification: state.draft.classification,
        brief: state.draft.brief,
        acceptance_criteria: state.draft.acceptance_criteria,
        due_at: due.toISOString(),
        auto_activate_departments: state.draft.auto_activate_departments,
        auto_add_policy_grant: state.draft.auto_add_policy_grant,
        auto_staff_vacant_heads: state.draft.auto_staff_vacant_heads,
        auto_wire_models: state.draft.auto_wire_models,
        auto_certify_onboarding: state.draft.auto_certify_onboarding,
        start_workers: state.draft.start_workers,
        department_budgets: state.draft.department_budgets,
        tasks: state.draft.tasks,
        repository: repo,
      };
    }

    async function runPreflight() {
      const rail = el('wiz-preflight-rail');
      if (rail) rail.innerHTML = '<p class="muted">Running live dependency &amp; budget preflight…</p>';
      try {
        const res = await fetch('/api/v1/projects/wizard/preflight', {
          method: 'POST',
          headers: { ...getHeaders(), 'Content-Type': 'application/json' },
          body: JSON.stringify({ payload: buildPayload() }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || 'Preflight failed');
        state.preflight = data;
      } catch (err) {
        state.preflight = {
          ready: false,
          checks: [],
          blockers: [err.message],
          warnings: [],
          total_budget_cents: 0,
          remaining_company_budget_cents: 0,
          company_budget_cap_cents: 0,
        };
      }
      renderPreflightRail();
      if (state.step === 2 || state.step === 5) renderStep();
    }

    function renderPreflightRail() {
      const rail = el('wiz-preflight-rail');
      if (!rail) return;
      const pre = state.preflight;
      if (!pre) {
        rail.innerHTML = '<p class="muted">Fill project details to evaluate live governance, seat, budget &amp; task dependency gates.</p>';
        return;
      }
      rail.replaceChildren();
      const hdr = document.createElement('div');
      hdr.className = 'wiz-rail-head';
      hdr.innerHTML = `<strong>Live Preflight Gate</strong><span class="desk-badge ${pre.ready ? 'ok' : 'warn'}">${pre.ready ? 'Ready to Launch' : pre.blockers.length + ' Blocker(s)'}</span>`;
      rail.appendChild(hdr);

      (pre.checks || []).forEach((chk) => {
        const card = document.createElement('div');
        card.className = 'wiz-check-item ' + (chk.ok ? 'is-ok' : 'is-bad');
        card.innerHTML = `<strong>${chk.ok ? '✓' : '✕'} ${chk.label}</strong><div class="muted">${chk.detail}</div>`;
        rail.appendChild(card);
      });

      const cap = pre.company_budget_cap_cents || 1;
      const pct = Math.min(100, Math.round((100 * (pre.total_budget_cents || 0)) / Math.max(1, pre.remaining_company_budget_cents || cap)));
      const bud = document.createElement('div');
      bud.className = 'wiz-budget-card';
      bud.innerHTML = `
        <div class="wiz-budget-top"><span>Allocated Budget</span><strong>$${((pre.total_budget_cents || 0) / 100).toFixed(2)} / $${((pre.remaining_company_budget_cents || 0) / 100).toFixed(2)}</strong></div>
        <div class="wiz-budget-bar"><div class="wiz-budget-fill" style="width:${pct}%"></div></div>
      `;
      rail.appendChild(bud);

      if (pre.warnings && pre.warnings.length) {
        const warnBox = document.createElement('div');
        warnBox.className = 'wiz-warn-box';
        warnBox.textContent = pre.warnings.join(' ');
        rail.appendChild(warnBox);
      }
    }

    function renderStepper() {
      document.querySelectorAll('#wiz-stepper [data-wiz-step]').forEach((btn) => {
        const s = Number(btn.dataset.wizStep);
        btn.classList.toggle('active', s === state.step);
        btn.classList.toggle('done', s < state.step);
      });
    }

    function syncSelectedTaskDepts() {
      const selected = Object.keys(state.draft.department_budgets);
      selected.forEach((did) => {
        if (!state.draft.tasks.some((t) => t.department_id === did)) {
          const prevKey = state.draft.tasks.length ? state.draft.tasks[state.draft.tasks.length - 1].key : null;
          state.draft.tasks.push({
            key: 'task-' + (state.draft.tasks.length + 1),
            department_id: did,
            title: did === 'quality' ? 'Independent QC inspection' : `${did} deliverable`,
            brief: `Complete ${did} scope for ${state.draft.title || state.draft.project_id || 'this project'}.`,
            acceptance_criteria: state.draft.acceptance_criteria,
            depends_on: did === 'quality' && prevKey ? [prevKey] : [],
          });
        }
      });
      state.draft.tasks = state.draft.tasks.filter((t) => selected.includes(t.department_id));
    }

    function renderStep() {
      renderStepper();
      const body = el('wiz-step-body');
      const backBtn = el('wiz-back-btn');
      const nextBtn = el('wiz-next-btn');
      const launchBtn = el('wiz-launch-btn');
      if (!body) return;

      if (state.launchedResult) {
        backBtn.hidden = true;
        nextBtn.hidden = true;
        launchBtn.hidden = true;
        const r = state.launchedResult;
        const tasksList = r.tasks || [];
        const delivList = r.deliverables || [];
        const staffedList = r.staffed_heads || [];
        body.innerHTML = `
          <div class="wiz-success-card">
            <h3>✓ Project Launched &amp; Workers Started</h3>
            <p>${r.detail || `<strong>${r.project_id}</strong> is enrolled, budgeted ($${((r.total_budget_cents || 0) / 100).toFixed(2)}), and delegated across ${(r.dispatches || []).length} department(s).`}</p>
            <ul class="wiz-summary-list">
              <li>Policy version: <strong>v${r.policy_version}</strong> · Budget allocated: <strong>$${((r.total_budget_cents || 0) / 100).toFixed(2)}</strong></li>
              ${staffedList.length ? `<li>Auto-staffed head seats: <strong>${staffedList.map((s) => `${s.display_name} (${s.department_id})`).join(', ')}</strong></li>` : ''}
              ${(r.activated_departments || []).length ? `<li>Auto-activated dormant departments: <strong>${r.activated_departments.join(', ')}</strong></li>` : ''}
              ${r.wired_models_count ? `<li>Auto-wired active API models: <strong>${r.wired_models_count} role(s)</strong></li>` : ''}
              ${r.repository_assignment ? `<li>Attached repository: <strong>${r.repository_assignment.name || r.repository_assignment.key}</strong> (${r.repository_assignment.source})</li>` : ''}
              <li>Tasks assigned to workers: <strong>${tasksList.length}</strong> · Initial deliverables produced: <strong>${delivList.length}</strong>${r.qc_inspections && r.qc_inspections.length ? ` · Independent QC passes: <strong>${r.qc_inspections.length}</strong>` : ''}</li>
            </ul>
              ${tasksList.length ? `
              <div style="margin-top:0.65rem">
                <strong>Assigned Worker Tasks (${tasksList.length})</strong>
                <ul class="wiz-summary-list">
                  ${tasksList.map((t) => `<li><strong>[${t.department_id}]</strong> ${t.title} — <code>${t.assigned_to}</code> · <span class="desk-badge ${t.status === 'produced' || t.status === 'completed' || t.status === 'accepted' ? 'ok' : 'neutral'}">${t.status}</span>${t.qc_verdict ? ` · <span class="desk-badge ok">QC ${t.qc_verdict}</span>` : ''}${t.artifact_hash ? ` · sha256 <code>${String(t.artifact_hash).slice(0, 12)}</code>` : ''}</li>`).join('')}
                </ul>
              </div>
            ` : ''}
            <div class="row" style="margin-top:0.85rem">
              <button type="button" class="chip chip-success" id="wiz-done-close">View Project Deliverables →</button>
              <button type="button" class="chip active" id="wiz-done-boardroom">Convene Boardroom Kickoff</button>
            </div>
          </div>
        `;
        el('wiz-done-boardroom')?.addEventListener('click', () => {
          close();
          onKickoffBoardroom(r.project_id, state.draft.brief);
        });
        el('wiz-done-close')?.addEventListener('click', () => {
          close();
          if (typeof onViewProject === 'function') onViewProject(r.project_id);
        });
        return;
      }

      backBtn.hidden = state.step === 1;
      nextBtn.hidden = state.step === 5;
      launchBtn.hidden = state.step !== 5;
      launchBtn.disabled = state.launching || !state.writable || !(state.preflight && state.preflight.ready);

      body.replaceChildren();

      if (state.step === 1) {
        const div = document.createElement('div');
        div.className = 'wiz-step-pane';
        div.innerHTML = `
          <h3>Step 1 — Project Basics &amp; Optional Repository</h3>
          <div class="cfg-grid-2">
            <div><label for="wiz-title">Project Name</label><input id="wiz-title" placeholder="e.g. Telemetry Hub v2" required/></div>
            <div><label for="wiz-project-id">Project ID</label><input id="wiz-project-id" placeholder="e.g. telemetry-hub-v2" required/></div>
            <div><label for="wiz-domain">Domain</label><select id="wiz-domain"><option value="software">Software</option><option value="hardware">Hardware / Embedded</option></select></div>
            <div><label for="wiz-classification">Data Classification</label><select id="wiz-classification"><option value="internal">internal</option><option value="public">public</option><option value="restricted">restricted</option></select></div>
          </div>
          <div id="wiz-platform-wrap" ${state.draft.domain === 'hardware' ? '' : 'hidden'}>
            <label for="wiz-platform">Hardware Platform</label>
            <select id="wiz-platform"><option value="esp32">ESP32</option><option value="raspberry-pi">Raspberry Pi</option><option value="rockpro64">RockPro64</option><option value="generic-sbc">Generic SBC</option></select>
          </div>
          <label for="wiz-brief">Project Brief</label>
          <textarea id="wiz-brief" rows="3" placeholder="Goals, scope, constraints, and key deliverables…"></textarea>
          <label for="wiz-criteria">Master Acceptance Criteria</label>
          <textarea id="wiz-criteria" rows="2"></textarea>
          <div class="cfg-grid-2" style="margin-top:0.35rem">
            <div><label for="wiz-due-days">Target Due Window</label><select id="wiz-due-days"><option value="3">In 3 days</option><option value="7">In 7 days</option><option value="14">In 14 days</option><option value="30">In 30 days</option></select></div>
            <div><label for="wiz-repo-key">Link Local / GitHub Project (optional)</label><select id="wiz-repo-key"></select></div>
          </div>
          <div class="wiz-repo-picker-bar" style="margin-top:0.45rem">
            <button type="button" class="chip active" id="wiz-browse-local-btn">📁 Browse Local Drive…</button>
            <button type="button" class="chip" id="wiz-browse-github-btn">🔒 Private / Public GitHub (PAT)…</button>
            <span id="wiz-repo-selected-badge" class="muted" style="font-size:0.8rem"></span>
            <button type="button" class="chip" id="wiz-repo-clear-btn" hidden>Clear</button>
          </div>
        `;
        body.appendChild(div);
        el('wiz-title').value = state.draft.title;
        el('wiz-project-id').value = state.draft.project_id;
        el('wiz-domain').value = state.draft.domain;
        el('wiz-platform').value = state.draft.platform;
        el('wiz-classification').value = state.draft.classification;
        el('wiz-brief').value = state.draft.brief;
        el('wiz-criteria').value = state.draft.acceptance_criteria;
        el('wiz-due-days').value = String(state.draft.due_days);

        const repoSel = el('wiz-repo-key');
        repoSel.replaceChildren(
          new Option('None — manage deliverables in CEO Desk', ''),
          ...state.localRepos.map((r) => new Option(`local: ${r.name || r.id}`, r.name || r.id))
        );
        if (state.draft.repo_source === 'local') {
          repoSel.value = state.draft.repo_key;
        } else {
          repoSel.value = '';
        }

        const updateRepoBadge = () => {
          const b = el('wiz-repo-selected-badge');
          const clr = el('wiz-repo-clear-btn');
          if (!b) return;
          if (state.draft.repo_key) {
            const kind = state.draft.repo_source === 'github_pat' ? 'GitHub PAT' : (state.draft.repo_source === 'local_path' ? 'Local Drive' : 'Local Repo');
            const depsNote = state.draft.repo_deps_count ? ` · ${state.draft.repo_deps_count} deps detected` : '';
            b.textContent = `Attached (${kind}): ${state.draft.repo_name || state.draft.repo_key}${depsNote}`;
            b.style.color = '#6ee7b7';
            if (clr) clr.hidden = false;
          } else {
            b.textContent = 'No folder or GitHub repository linked (no GitHub App needed).';
            b.style.color = '';
            if (clr) clr.hidden = true;
          }
        };
        updateRepoBadge();

        const openBrowser = (initialTab) => {
          if (!global.__repoBrowser) return;
          global.__repoBrowser.open({
            initialTab,
            onSelect: (info) => {
              state.draft.repo_source = info.source || 'local_path';
              state.draft.repo_key = info.key || info.path || info.full_name || '';
              state.draft.repo_name = info.full_name || info.name || state.draft.repo_key;
              state.draft.repo_deps_count = (info.dependencies || []).length;
              state.draft.repo_dept = 'engineering';
              if (!state.draft.title && state.draft.repo_name) {
                const cleanName = state.draft.repo_name.split('/').pop();
                state.draft.title = cleanName;
                if (!state.idTouched) state.draft.project_id = slugify(cleanName);
                el('wiz-title').value = state.draft.title;
                el('wiz-project-id').value = state.draft.project_id;
              }
              repoSel.value = '';
              updateRepoBadge();
              runPreflight();
            },
          });
        };
        el('wiz-browse-local-btn')?.addEventListener('click', () => openBrowser('local'));
        el('wiz-browse-github-btn')?.addEventListener('click', () => openBrowser('github'));
        el('wiz-repo-clear-btn')?.addEventListener('click', () => {
          state.draft.repo_source = '';
          state.draft.repo_key = '';
          state.draft.repo_name = '';
          state.draft.repo_deps_count = 0;
          state.draft.repo_dept = '';
          repoSel.value = '';
          updateRepoBadge();
          runPreflight();
        });

        el('wiz-title').addEventListener('input', (e) => {
          state.draft.title = e.target.value;
          if (!state.idTouched) {
            state.draft.project_id = slugify(e.target.value);
            el('wiz-project-id').value = state.draft.project_id;
          }
        });
        el('wiz-project-id').addEventListener('input', (e) => {
          state.idTouched = true;
          state.draft.project_id = slugify(e.target.value);
        });
        el('wiz-domain').addEventListener('change', (e) => {
          state.draft.domain = e.target.value;
          el('wiz-platform-wrap').hidden = state.draft.domain !== 'hardware';
        });
        el('wiz-platform').addEventListener('change', (e) => { state.draft.platform = e.target.value; });
        el('wiz-classification').addEventListener('change', (e) => { state.draft.classification = e.target.value; });
        el('wiz-brief').addEventListener('input', (e) => { state.draft.brief = e.target.value; });
        el('wiz-criteria').addEventListener('input', (e) => { state.draft.acceptance_criteria = e.target.value; });
        el('wiz-due-days').addEventListener('change', (e) => { state.draft.due_days = Number(e.target.value); });
        repoSel.addEventListener('change', (e) => {
          state.draft.repo_key = e.target.value;
          state.draft.repo_name = e.target.value;
          state.draft.repo_source = e.target.value ? 'local' : '';
          state.draft.repo_dept = e.target.value ? 'engineering' : '';
          state.draft.repo_deps_count = 0;
          updateRepoBadge();
        });
      } else if (state.step === 2) {
        const div = document.createElement('div');
        div.className = 'wiz-step-pane';
        div.innerHTML = `
          <h3>Step 2 — Start Dependencies &amp; Auto-Fulfillment</h3>
          <p class="muted">The wizard automatically fulfills every required start dependency below so your workers can begin immediately upon launch.</p>
          <div class="wiz-toggle-list">
            <label class="wiz-toggle-card">
              <input type="checkbox" id="wiz-auto-grant"/>
              <div><strong>Automatically add scoped Policy Grants (owner &amp; department leads)</strong><div class="muted">Proposes &amp; approves versioned non-wildcard grants covering <code>${state.draft.project_id || 'this project'}</code> so workers can execute tasks.</div></div>
            </label>
            <label class="wiz-toggle-card">
              <input type="checkbox" id="wiz-auto-activate"/>
              <div><strong>Automatically activate dormant selected departments</strong><div class="muted">Enables selected dormant departments (e.g. Product, Sales, Legal, Support, Custom Depts) for this project.</div></div>
            </label>
            <label class="wiz-toggle-card">
              <input type="checkbox" id="wiz-auto-staff"/>
              <div><strong>Automatically staff vacant department head seats</strong><div class="muted">Hires &amp; appoints department leads for any vacant selected seats so dispatches start immediately instead of blocking.</div></div>
            </label>
            <label class="wiz-toggle-card">
              <input type="checkbox" id="wiz-auto-wire"/>
              <div><strong>Automatically wire active API Manager models to departments</strong><div class="muted">Connects your active API Manager key (Gemini / OpenAI / Anthropic) to every selected department.</div></div>
            </label>
            <label class="wiz-toggle-card">
              <input type="checkbox" id="wiz-auto-certify"/>
              <div><strong>Complete &amp; certify required onboarding training for assigned leads</strong><div class="muted">Records auditable onboarding compliance study &amp; HR certification so seated leads can accept queued tasks immediately.</div></div>
            </label>
          </div>
          <div class="row" style="margin-top:0.75rem">
            <button type="button" class="chip" id="wiz-recheck-btn">Re-run Preflight Check</button>
          </div>
        `;
        body.appendChild(div);
        el('wiz-auto-grant').checked = state.draft.auto_add_policy_grant;
        el('wiz-auto-activate').checked = state.draft.auto_activate_departments;
        el('wiz-auto-staff').checked = state.draft.auto_staff_vacant_heads;
        el('wiz-auto-wire').checked = state.draft.auto_wire_models;
        el('wiz-auto-certify').checked = state.draft.auto_certify_onboarding;
        el('wiz-auto-grant').addEventListener('change', (e) => {
          state.draft.auto_add_policy_grant = e.target.checked;
          runPreflight();
        });
        el('wiz-auto-activate').addEventListener('change', (e) => {
          state.draft.auto_activate_departments = e.target.checked;
          runPreflight();
        });
        el('wiz-auto-staff').addEventListener('change', (e) => {
          state.draft.auto_staff_vacant_heads = e.target.checked;
          runPreflight();
        });
        el('wiz-auto-wire').addEventListener('change', (e) => {
          state.draft.auto_wire_models = e.target.checked;
          runPreflight();
        });
        el('wiz-auto-certify').addEventListener('change', (e) => {
          state.draft.auto_certify_onboarding = e.target.checked;
          runPreflight();
        });
        el('wiz-recheck-btn').addEventListener('click', runPreflight);
      } else if (state.step === 3) {
        const div = document.createElement('div');
        div.className = 'wiz-step-pane';
        div.innerHTML = `
          <h3>Step 3 — Select Departments &amp; USD Budgets</h3>
          <p class="muted">Choose which departments collaborate on this project and set each team’s budget cap in USD (stored as integer cents).</p>
          <div id="wiz-dept-grid" class="wiz-dept-grid"></div>
        `;
        body.appendChild(div);
        const grid = el('wiz-dept-grid');
        state.departments.forEach((d) => {
          const checked = Object.prototype.hasOwnProperty.call(state.draft.department_budgets, d.id);
          const cents = checked ? state.draft.department_budgets[d.id] : 300;
          const card = document.createElement('div');
          card.className = 'wiz-dept-card' + (checked ? ' is-selected' : '');
          card.innerHTML = `
            <label class="wiz-dept-head">
              <input type="checkbox" data-wiz-dept="${d.id}" ${checked ? 'checked' : ''}/>
              <strong>${d.name}</strong>
            </label>
            <div class="muted" style="font-size:0.75rem">${d.seat?.principal_id ? 'Head seated ✓' : 'Head vacant'} · ${d.status || 'active'}</div>
            <div class="wiz-dept-usd">
              <span>$</span>
              <input type="number" step="0.50" min="0" data-wiz-usd="${d.id}" value="${(cents / 100).toFixed(2)}" ${checked ? '' : 'disabled'}/>
            </div>
          `;
          const cb = card.querySelector(`[data-wiz-dept="${d.id}"]`);
          const usd = card.querySelector(`[data-wiz-usd="${d.id}"]`);
          cb.addEventListener('change', () => {
            if (cb.checked) {
              state.draft.department_budgets[d.id] = Math.max(0, Math.round(Number(usd.value || 0) * 100));
              usd.disabled = false;
              card.classList.add('is-selected');
            } else {
              delete state.draft.department_budgets[d.id];
              usd.disabled = true;
              card.classList.remove('is-selected');
            }
            syncSelectedTaskDepts();
            runPreflight();
          });
          usd.addEventListener('input', () => {
            if (cb.checked) {
              state.draft.department_budgets[d.id] = Math.max(0, Math.round(Number(usd.value || 0) * 100));
              runPreflight();
            }
          });
          grid.appendChild(card);
        });
      } else if (state.step === 4) {
        syncSelectedTaskDepts();
        const div = document.createElement('div');
        div.className = 'wiz-step-pane';
        div.innerHTML = `
          <div class="row" style="justify-content:space-between;align-items:center">
            <div><h3>Step 4 — Tasks, Criteria &amp; Dependencies</h3><p class="muted" style="margin:0">Define each department’s deliverable and upstream handoff dependencies (cycle-checked).</p></div>
            <button type="button" class="chip" id="wiz-add-task-btn">+ Add Task</button>
          </div>
          <div id="wiz-task-list" class="wiz-task-list"></div>
        `;
        body.appendChild(div);
        const list = el('wiz-task-list');
        const selectedDepts = Object.keys(state.draft.department_budgets);

        state.draft.tasks.forEach((task, idx) => {
          const card = document.createElement('div');
          card.className = 'wiz-task-card';
          const depOpts = state.draft.tasks
            .filter((other) => other.key !== task.key)
            .map((other) => `<option value="${other.key}" ${(task.depends_on || []).includes(other.key) ? 'selected' : ''}>${other.key}: ${other.department_id} — ${other.title}</option>`)
            .join('');
          const deptOpts = selectedDepts
            .map((did) => `<option value="${did}" ${did === task.department_id ? 'selected' : ''}>${did}</option>`)
            .join('');
          card.innerHTML = `
            <div class="wiz-task-head">
              <strong>${task.key}</strong>
              <button type="button" class="chip" data-wiz-del-task="${idx}">Remove</button>
            </div>
            <div class="cfg-grid-2">
              <label>Department<select data-wiz-tfield="department_id">${deptOpts}</select></label>
              <label>Depends On<select data-wiz-tfield="depends_on"><option value="">None (starts immediately)</option>${depOpts}</select></label>
            </div>
            <label>Deliverable Title<input data-wiz-tfield="title" data-help-title="Deliverable Title" data-help-desc="Concrete output expected from this department." data-help-examples='["Build REST API & unit tests","Design 3D icons & layout","Independent QC diff audit"]' value="${(task.title || '').replace(/"/g, '&quot;')}"/></label>
            <label>Acceptance Criteria<input data-wiz-tfield="acceptance_criteria" data-help-title="Task Acceptance Criteria" data-help-desc="Objective checks required before QC accepts this task." data-help-examples='["All tests pass with zero regressions","UI verified on desktop & mobile with 0px overflow"]' value="${(task.acceptance_criteria || '').replace(/"/g, '&quot;')}"/></label>
          `;
          card.querySelector('[data-wiz-del-task]').addEventListener('click', () => {
            state.draft.tasks.splice(idx, 1);
            renderStep();
            runPreflight();
          });
          card.querySelectorAll('[data-wiz-tfield]').forEach((inp) => {
            inp.addEventListener('change', () => {
              const f = inp.dataset.wizTfield;
              if (f === 'depends_on') {
                task.depends_on = inp.value ? [inp.value] : [];
              } else {
                task[f] = inp.value;
              }
              runPreflight();
            });
            if (inp.tagName === 'INPUT') {
              inp.addEventListener('input', () => {
                task[inp.dataset.wizTfield] = inp.value;
              });
            }
          });
          list.appendChild(card);
        });

        el('wiz-add-task-btn').addEventListener('click', () => {
          const firstDept = selectedDepts[0] || 'engineering';
          state.draft.tasks.push({
            key: 'task-' + (state.draft.tasks.length + 1),
            department_id: firstDept,
            title: 'Additional deliverable',
            brief: state.draft.brief,
            acceptance_criteria: state.draft.acceptance_criteria,
            depends_on: [],
          });
          renderStep();
          runPreflight();
        });
      } else if (state.step === 5) {
        const p = buildPayload();
        const totalCents = Object.values(p.department_budgets).reduce((a, b) => a + Number(b || 0), 0);
        const div = document.createElement('div');
        div.className = 'wiz-step-pane';
        div.innerHTML = `
          <h3>Step 5 — Final Review, Dependencies &amp; Worker Launch</h3>
          <div class="wiz-review-box">
            <div><strong>Project:</strong> ${p.title || p.project_id} (<code>${p.project_id}</code>) · ${p.domain} · ${p.classification}</div>
            <div><strong>Total Budget:</strong> $${(totalCents / 100).toFixed(2)} across ${Object.keys(p.department_budgets).length} department(s)</div>
            ${p.repository ? `<div><strong>Repository:</strong> ${p.repository.source} — <code>${p.repository.key}</code></div>` : ''}
            <div><strong>Brief:</strong> ${(p.brief || '').slice(0, 260)}</div>
            <div><strong>Tasks (${p.tasks.length}):</strong></div>
            <ul class="wiz-summary-list">
              ${p.tasks.map((t) => `<li><strong>[${t.department_id}]</strong> ${t.title}${t.depends_on?.length ? ` <span class="muted">(depends on ${t.depends_on.join(', ')})</span>` : ''}</li>`).join('')}
            </ul>
          </div>
          <label class="wiz-toggle-card" style="margin-top:0.65rem">
            <input type="checkbox" id="wiz-start-workers"/>
            <div><strong>Assign tasks &amp; start initial worker execution immediately</strong><div class="muted">Queues all tasks to seated department leads and executes ready root deliverables via your active AI models with SHA-256 artifacts &amp; QC inspection.</div></div>
          </label>
          <p id="wiz-launch-status" class="muted" style="margin-top:0.6rem"></p>
        `;
        body.appendChild(div);
        el('wiz-start-workers').checked = state.draft.start_workers;
        el('wiz-start-workers').addEventListener('change', (e) => { state.draft.start_workers = e.target.checked; });
      }

      if (global.FSFieldHelp) global.FSFieldHelp.scan(body);
    }

    async function launch() {
      if (state.launching || !state.writable) return;
      state.launching = true;
      const status = el('wiz-launch-status');
      if (status) status.textContent = 'Enrolling project, checking grants, allocating budgets & delegating tasks…';
      renderStep();
      try {
        const res = await fetch('/api/v1/projects/wizard/launch', {
          method: 'POST',
          headers: {
            ...getHeaders(),
            'Content-Type': 'application/json',
            'Idempotency-Key': 'desk-wizard-' + crypto.getRandomValues(new Uint32Array(4)).join('-'),
          },
          body: JSON.stringify({ payload: buildPayload() }),
        });
        const body = await res.json();
        if (!res.ok) throw new Error(body.detail || 'Wizard launch failed');
        state.launchedResult = body.result || body;
        state.launching = false;
        renderStep();
        onLaunched(state.launchedResult);
      } catch (err) {
        state.launching = false;
        renderStep();
        const st = el('wiz-launch-status');
        if (st) st.textContent = 'Launch blocked: ' + err.message;
      }
    }

    function open() {
      resetDraft();
      modal.hidden = false;
      renderStep();
      runPreflight();
    }

    function close() {
      modal.hidden = true;
    }

    el('wiz-close-btn')?.addEventListener('click', close);
    el('wiz-back-btn')?.addEventListener('click', () => {
      if (state.step > 1) {
        state.step -= 1;
        renderStep();
      }
    });
    el('wiz-next-btn')?.addEventListener('click', async () => {
      if (state.step < 5) {
        state.step += 1;
        renderStep();
        await runPreflight();
      }
    });
    el('wiz-launch-btn')?.addEventListener('click', launch);
    document.querySelectorAll('#wiz-stepper [data-wiz-step]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        if (state.launchedResult) return;
        state.step = Number(btn.dataset.wizStep);
        renderStep();
        await runPreflight();
      });
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !modal.hidden) close();
    });

    return {
      open,
      close,
      setWrite(flag) {
        state.writable = !!flag;
        document.querySelectorAll('[data-open-project-wizard]').forEach((btn) => {
          btn.disabled = !state.writable;
        });
      },
      setContext({ departments, localRepos }) {
        state.departments = (departments || []).filter((d) => d.status !== 'retired');
        state.localRepos = localRepos || [];
      },
    };
  }

  global.createProjectWizard = createProjectWizard;
})(window);
