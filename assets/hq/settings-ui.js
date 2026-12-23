/* FS-Corporation CEO Desk: Full Settings, Config & Agent API Role Routing UI */
(function (global) {
  'use strict';

  const DEFAULT_CAPS = ['text', 'code_review', 'code_generation', 'reasoning', 'tool_use', 'vision', 'planning', 'image_generation'];
  const DEFAULT_DATA = ['public', 'internal', 'restricted'];

  function el(tag, attrs, text) {
    const node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(k => {
        if (k === 'class') node.className = attrs[k];
        else if (k === 'hidden') node.hidden = !!attrs[k];
        else if (k === 'disabled') node.disabled = !!attrs[k];
        else if (k === 'checked') node.checked = !!attrs[k];
        else if (k === 'value') node.value = attrs[k];
        else if (attrs[k] !== undefined && attrs[k] !== null) node.setAttribute(k, String(attrs[k]));
      });
    }
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function create(opts) {
    const getHeaders = opts.getHeaders;
    const onReloadAll = opts.onReloadAll || function () {};
    const onPauseRevoked = opts.onPauseRevoked || function () {};
    const onModelRevoked = opts.onModelRevoked || function () {};

    let pauseEnabled = false;
    let modelAssignEnabled = false;
    let enrollEnabled = false;
    let activeSettingsTab = 'runtime';
    let activeApiSubtab = 'limits';
    let roleFilterKind = 'all';
    let roleSearch = '';

    let state = {
      profiles: [],
      usageByProfile: {},
      activeKeys: [],
      presets: [],
      providers: [],
      capabilities: DEFAULT_CAPS.slice(),
      dataClasses: DEFAULT_DATA.slice(),
      assignments: { current: [], roles: [], history: [] },
      settings: [],
      settingsDraft: {},
      secrets: [],
      feeds: [],
    };

    function fmtUsd(cents) {
      const n = Number(cents || 0);
      return '$' + (n / 100).toFixed(2);
    }

    async function apiFetch(path, options) {
      const hdrs = Object.assign({}, getHeaders(), (options && options.headers) || {});
      const res = await fetch(path, Object.assign({ credentials: 'same-origin' }, options || {}, { headers: hdrs }));
      if (!res.ok) {
        if (res.status === 403) {
          if (path.indexOf('/api/v1/model-') === 0) onModelRevoked();
          if (path.indexOf('/api/v1/settings') === 0) onPauseRevoked();
        }
        let msg = res.status + ' ' + res.statusText;
        try {
          const j = await res.json();
          if (j && j.detail) msg = String(j.detail);
        } catch (e) {}
        throw new Error(msg);
      }
      return res.json();
    }

    async function apiCmd(method, path, payload, idemPrefix) {
      return apiFetch(path, {
        method: method,
        headers: {
          'Content-Type': 'application/json',
          'Idempotency-Key': (idemPrefix || 'desk-cfg') + '-' + Date.now() + '-' + Math.random().toString(36).slice(2, 8),
        },
        body: method === 'DELETE' ? undefined : JSON.stringify({ payload: payload || {} }),
      });
    }

    function setScopes(s) {
      pauseEnabled = !!s.pause;
      modelAssignEnabled = !!s.modelAssign;
      enrollEnabled = !!s.enroll;
      const modelNotice = document.getElementById('agent-routing-scope-notice');
      if (modelNotice) modelNotice.hidden = modelAssignEnabled;
      const settingsNotice = document.getElementById('settings-scope-notice');
      if (settingsNotice) settingsNotice.hidden = pauseEnabled;
      document.querySelectorAll('[data-model-assign]').forEach(node => { node.disabled = !modelAssignEnabled; });
      document.querySelectorAll('[data-settings-pause]').forEach(node => { node.disabled = !pauseEnabled; });
      document.querySelectorAll('[data-feed-enroll]').forEach(node => { node.disabled = !enrollEnabled; });
    }

    function renderActiveKeysBanner() {
      const host = document.getElementById('agent-active-keys-list');
      if (!host) return;
      host.innerHTML = '';
      const keys = state.activeKeys || [];
      if (!keys.length) {
        host.appendChild(el('span', { class: 'cfg-pill warn' }, 'No active provider API keys yet — add a key in FS-Corporation API Manager'));
        return;
      }
      keys.forEach(k => {
        const src = k.source === 'vault' ? 'API Manager vault' : 'host env';
        host.appendChild(el('span', { class: 'cfg-pill ok' },
          '✓ ' + k.name + (k.masked ? (' (' + k.masked + ')') : '') + ' · ' + src));
      });
    }

    async function runAutoAssign(overwriteExisting) {
      const st = document.getElementById('agent-auto-assign-status');
      if (st) st.textContent = 'Detecting active keys and assigning models to roles…';
      try {
        const res = await apiCmd('POST', '/api/v1/model-routing/auto-assign', { overwrite_existing: !!overwriteExisting }, 'desk-auto-assign');
        const out = (res && res.result) || res || {};
        if (st) st.textContent = out.detail || (out.ok ? 'Roles auto-assigned.' : 'No active keys found.');
        await refreshRouting();
      } catch (e) {
        if (st) st.textContent = 'Auto-assign failed: ' + (e.message || e);
      }
    }

    function populatePresetBar() {
      const host = document.getElementById('agent-presets-bar');
      if (!host) return;
      host.innerHTML = '';
      (state.presets || []).forEach(preset => {
        const btn = el('button', { type: 'button', class: 'chip', 'data-preset-id': preset.id }, preset.label);
        btn.addEventListener('click', () => fillProfileForm(preset.id, {
          provider: preset.provider,
          model: preset.model,
          base_url: preset.base_url || '',
          credential_ref: preset.credential_ref || '',
          capabilities: preset.capabilities || ['text'],
          allowed_data: preset.allowed_data || ['public'],
          cents_per_1k_tokens: preset.cents_per_1k_tokens ?? 0,
          thinking_level: preset.thinking_level || 'off',
          enabled: true,
          label: preset.label,
        }));
        host.appendChild(btn);
      });
    }

    function populateProviderSelect() {
      const sel = document.getElementById('agent-profile-provider');
      if (!sel) return;
      const prev = sel.value;
      sel.innerHTML = '';
      (state.providers.length ? state.providers : ['openai', 'anthropic', 'gemini', 'openrouter', 'groq', 'deepseek', 'mistral', 'ollama', 'lmstudio', 'vllm', 'openai-compatible', 'custom-agent', 'mock']).forEach(p => {
        sel.appendChild(el('option', { value: p }, p));
      });
      if (prev) sel.value = prev;
    }

    function renderCheckboxes(containerId, items, selectedList, prefix) {
      const host = document.getElementById(containerId);
      if (!host) return;
      host.innerHTML = '';
      const set = new Set(selectedList || []);
      items.forEach(item => {
        const lbl = el('label', { class: 'cfg-check-pill' });
        const cb = el('input', { type: 'checkbox', value: item, id: prefix + '-' + item, checked: set.has(item) });
        lbl.appendChild(cb);
        lbl.appendChild(document.createTextNode(' ' + item));
        host.appendChild(lbl);
      });
    }

    function checkedValues(containerId) {
      const host = document.getElementById(containerId);
      if (!host) return [];
      return Array.from(host.querySelectorAll('input[type="checkbox"]:checked')).map(i => i.value);
    }

    function fillProfileForm(id, body) {
      const b = body || {};
      const setVal = (eid, val) => { const n = document.getElementById(eid); if (n) n.value = val == null ? '' : String(val); };
      setVal('agent-profile-id', id || '');
      setVal('agent-profile-label', b.label || '');
      setVal('agent-profile-provider', b.provider || 'openai');
      setVal('agent-profile-model', b.model || '');
      setVal('agent-profile-base-url', b.base_url || '');
      setVal('agent-profile-cred-ref', b.credential_ref || '');
      setVal('agent-profile-cents', b.cents_per_1k_tokens != null ? b.cents_per_1k_tokens : '');
      setVal('agent-profile-max-tokens', b.max_tokens != null ? b.max_tokens : '');
      setVal('agent-profile-thinking', b.thinking_level || 'off');
      setVal('agent-profile-token-budget', b.token_budget != null ? b.token_budget : '');
      setVal('agent-profile-spend-limit', b.spend_limit_cents > 0 ? (b.spend_limit_cents / 100).toFixed(2) : '');
      setVal('agent-profile-headers', b.headers ? JSON.stringify(b.headers) : '');
      setVal('agent-profile-notes', b.notes || '');
      const en = document.getElementById('agent-profile-enabled');
      if (en) en.checked = b.enabled !== false;
      renderCheckboxes('agent-profile-caps', state.capabilities, b.capabilities || ['text', 'code_review'], 'cap');
      renderCheckboxes('agent-profile-data', state.dataClasses, b.allowed_data || ['public'], 'dataclass');
      const status = document.getElementById('agent-profile-form-status');
      if (status) status.textContent = id ? ('Loaded ' + id + ' into editor.') : '';
      if (id) {
        const acc = document.getElementById('agent-profile-accordion');
        if (acc) acc.open = true;
      }
    }

    function renderSpendLimitsGrid() {
      const host = document.getElementById('agent-spend-limits-grid');
      if (!host) return;
      host.innerHTML = '';
      const activeProfiles = (state.profiles || []).filter((p) => {
        const b = p.body || {};
        return !String(b.model || '').startsWith('configure-');
      });
      if (!activeProfiles.length) {
        host.appendChild(el('p', { class: 'muted' }, 'No active AI agent API connections yet. Add a key in API Manager or configure a profile to set dollar limits.'));
        return;
      }
      activeProfiles.forEach((p) => {
        const b = p.body || {};
        const usage = state.usageByProfile[p.id] || {};
        const spentCents = Number(usage.cost_cents || 0);
        const limitCents = Number(p.spend_limit_cents || b.spend_limit_cents || 0);
        const exceeded = limitCents > 0 && spentCents >= limitCents;
        const pct = limitCents > 0 ? Math.min(100, Math.round((spentCents / limitCents) * 100)) : 0;

        const card = el('div', { class: 'cfg-card spend-limit-card', 'data-spend-profile-id': p.id });
        const head = el('div', { class: 'cfg-card-head' });
        const left = el('div');
        left.appendChild(el('strong', null, p.id + (b.label ? ' — ' + b.label : '')));
        left.appendChild(el('div', { class: 'muted', style: 'font-size:0.79rem' }, (b.provider || '?') + ' · ' + (b.model || '?')));
        head.appendChild(left);

        const pillWrap = el('div', { class: 'row', style: 'margin:0' });
        if (exceeded) {
          pillWrap.appendChild(el('span', { class: 'desk-badge danger' }, 'LIMIT REACHED'));
        } else if (limitCents > 0) {
          pillWrap.appendChild(el('span', { class: pct >= 80 ? 'desk-badge warn' : 'desk-badge ok' }, fmtUsd(spentCents) + ' / ' + fmtUsd(limitCents)));
        } else {
          pillWrap.appendChild(el('span', { class: 'desk-badge info' }, fmtUsd(spentCents) + ' · Unlimited'));
        }
        head.appendChild(pillWrap);
        card.appendChild(head);

        if (limitCents > 0) {
          const prog = el('div', { class: 'desk-progress' });
          const fill = el('div', {
            class: 'desk-progress-fill' + (exceeded || pct >= 95 ? ' is-danger' : pct >= 75 ? ' is-warn' : ''),
            style: 'width:' + pct + '%',
          });
          prog.appendChild(fill);
          card.appendChild(prog);
        }

        const ctrlRow = el('div', { class: 'spend-limit-inline' });
        const lbl = el('label', { style: 'margin:0;font-size:0.78rem' }, 'Dollar cap ($ USD, 0 = unlimited):');
        const inp = el('input', {
          type: 'number',
          min: '0',
          step: '0.50',
          value: limitCents > 0 ? (limitCents / 100).toFixed(2) : '0',
          'aria-label': 'Dollar spend limit for ' + p.id,
          'data-spend-input': p.id,
          'data-model-assign': '1',
          disabled: !modelAssignEnabled,
        });
        const saveBtn = el('button', {
          type: 'button',
          class: 'chip active',
          'data-spend-save': p.id,
          'data-model-assign': '1',
          disabled: !modelAssignEnabled,
        }, 'Save $ Limit');
        const msg = el('span', { class: 'muted', style: 'font-size:0.78rem' });

        saveBtn.addEventListener('click', async () => {
          const val = parseFloat(inp.value || '0');
          if (!Number.isFinite(val) || val < 0) {
            msg.textContent = 'Enter a non-negative USD amount.';
            return;
          }
          msg.textContent = 'Saving…';
          try {
            await apiCmd('POST', '/api/v1/model-profiles/' + encodeURIComponent(p.id) + '/spend-limit', { spend_limit_usd: val }, 'desk-spend-lim-' + p.id);
            msg.textContent = val > 0 ? ('Cap set to $' + val.toFixed(2) + '.') : 'Set to unlimited.';
            await refreshRouting();
          } catch (e) {
            msg.textContent = 'Error: ' + (e.message || e);
          }
        });

        ctrlRow.appendChild(lbl);
        ctrlRow.appendChild(inp);
        ctrlRow.appendChild(saveBtn);
        ctrlRow.appendChild(msg);
        card.appendChild(ctrlRow);
        host.appendChild(card);
      });
    }

    function renderProfilesList() {
      const host = document.getElementById('agent-profiles-list');
      if (!host) return;
      host.innerHTML = '';
      if (!state.profiles.length) {
        host.appendChild(el('p', { class: 'muted' }, 'No agent API profiles yet. Click "Seed starter profiles" or choose a preset above.'));
        return;
      }
      state.profiles.forEach(p => {
        const b = p.body || {};
        const usage = state.usageByProfile[p.id] || {};
        const spentCents = Number(usage.cost_cents || 0);
        const limitCents = Number(p.spend_limit_cents || b.spend_limit_cents || 0);
        const card = el('div', { class: 'cfg-card', 'data-agent-profile-id': p.id });
        const head = el('div', { class: 'cfg-card-head' });
        const titleWrap = el('div');
        titleWrap.appendChild(el('strong', null, p.id + (b.label ? ' — ' + b.label : '')));
        titleWrap.appendChild(el('div', { class: 'muted' }, (b.provider || '?') + ' · ' + (b.model || '(unset)') + (b.base_url ? ' · ' + b.base_url : '')));
        head.appendChild(titleWrap);

        const badges = el('div', { class: 'row' });
        badges.appendChild(el('span', { class: p.enabled ? 'cfg-pill ok' : 'cfg-pill off' }, p.enabled ? 'Enabled' : 'Disabled'));
        if (limitCents > 0) {
          const hit = spentCents >= limitCents;
          badges.appendChild(el('span', { class: hit ? 'cfg-pill warn' : 'cfg-pill ok' },
            hit ? ('LIMIT REACHED: ' + fmtUsd(spentCents) + '/' + fmtUsd(limitCents)) : ('Cap: ' + fmtUsd(spentCents) + ' / ' + fmtUsd(limitCents))));
        }
        if (p.credential_ref) {
          badges.appendChild(el('span', { class: p.credential_configured ? 'cfg-pill ok' : 'cfg-pill warn' },
            p.credential_configured ? ('Key ready: ' + p.credential_ref) : ('Missing env: ' + p.credential_ref)));
        } else {
          badges.appendChild(el('span', { class: 'cfg-pill ok' }, b.provider === 'mock' ? 'Offline mock' : 'Keyless local'));
        }
        head.appendChild(badges);
        card.appendChild(head);

        const meta = el('div', { class: 'muted', style: 'font-size:0.84rem;margin-top:0.35rem' },
          'Thinking: ' + (p.thinking_level || b.thinking_level || 'off')
          + ' · $ Limit: ' + (limitCents > 0 ? fmtUsd(limitCents) : 'unlimited')
          + ' · Token budget: ' + (p.token_budget > 0 ? p.token_budget.toLocaleString() : 'unlimited')
          + ' · Capabilities: ' + ((b.capabilities || []).join(', ') || 'none')
          + ' · Data: ' + ((b.allowed_data || []).join(', ') || 'none')
          + ' · Rate: ' + (b.cents_per_1k_tokens != null ? (b.cents_per_1k_tokens + '¢/1k') : 'global default')
          + (b.max_tokens ? (' · Max tokens: ' + b.max_tokens) : '')
        );
        card.appendChild(meta);

        const probeOut = el('div', { class: 'muted', style: 'font-size:0.82rem;margin-top:0.25rem' });
        card.appendChild(probeOut);

        const actions = el('div', { class: 'row', style: 'margin-top:0.45rem' });
        const editBtn = el('button', { type: 'button', class: 'chip' }, 'Edit');
        editBtn.addEventListener('click', () => {
          fillProfileForm(p.id, b);
          const formEl = document.getElementById('agent-profile-form');
          if (formEl) formEl.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        });
        const toggleBtn = el('button', { type: 'button', class: 'chip', 'data-model-assign': '1', disabled: !modelAssignEnabled }, p.enabled ? 'Disable' : 'Enable');
        toggleBtn.addEventListener('click', async () => {
          try {
            await apiCmd('POST', '/api/v1/model-profiles/' + encodeURIComponent(p.id) + '/toggle', { enabled: !p.enabled }, 'desk-prof-toggle-' + p.id);
            await refreshRouting();
          } catch (e) {
            probeOut.textContent = 'Toggle failed: ' + (e.message || e);
          }
        });
        const probeBtn = el('button', { type: 'button', class: 'chip' }, 'Check readiness');
        probeBtn.addEventListener('click', async () => {
          probeOut.textContent = 'Checking…';
          try {
            const res = await apiCmd('POST', '/api/v1/model-profiles/' + encodeURIComponent(p.id) + '/probe', { live: true }, 'desk-prof-probe-' + p.id);
            probeOut.textContent = (res.ready ? 'READY: ' : 'NOT READY: ') + (res.detail || '');
          } catch (e) {
            probeOut.textContent = 'Probe error: ' + (e.message || e);
          }
        });
        const delBtn = el('button', { type: 'button', class: 'chip', 'data-model-assign': '1', disabled: !modelAssignEnabled }, 'Delete');
        delBtn.addEventListener('click', async () => {
          if (!window.confirm('Delete agent API profile "' + p.id + '"?')) return;
          try {
            await apiCmd('DELETE', '/api/v1/model-profiles/' + encodeURIComponent(p.id), null, 'desk-prof-del-' + p.id);
            await refreshRouting();
          } catch (e) {
            probeOut.textContent = 'Delete blocked: ' + (e.message || e);
          }
        });
        actions.appendChild(editBtn);
        actions.appendChild(toggleBtn);
        actions.appendChild(probeBtn);
        actions.appendChild(delBtn);
        card.appendChild(actions);
        host.appendChild(card);
      });
    }

    function fillProfileOptions(selectEl, selectedId, includeEmptyLabel) {
      selectEl.innerHTML = '';
      if (includeEmptyLabel) {
        selectEl.appendChild(el('option', { value: '' }, includeEmptyLabel));
      }
      state.profiles.forEach(p => {
        const b = p.body || {};
        const tag = p.enabled ? '' : ' [disabled]';
        const label = p.id + ' (' + (b.provider || '?') + ': ' + (b.model || '?') + ')' + tag;
        selectEl.appendChild(el('option', { value: p.id }, label));
      });
      if (selectedId) selectEl.value = selectedId;
    }

    function renderRoleMatrix() {
      const host = document.getElementById('role-routing-matrix');
      if (!host) return;
      host.innerHTML = '';
      const roles = (state.assignments && state.assignments.roles) || [];
      const q = (roleSearch || '').trim().toLowerCase();
      const filtered = roles.filter(r => {
        if (roleFilterKind !== 'all' && r.scope_kind !== roleFilterKind) return false;
        if (!q) return true;
        const hay = [r.label, r.scope_kind, r.scope_id, r.department_name, r.department_id, r.effective_profile_id, r.direct_profile_id].join(' ').toLowerCase();
        return hay.indexOf(q) !== -1;
      });
      if (!filtered.length) {
        host.appendChild(el('p', { class: 'muted' }, 'No roles match the current filter.'));
        return;
      }
      const table = el('div', { class: 'cfg-role-table' });
      filtered.forEach(r => {
        const row = el('div', { class: 'cfg-role-row', 'data-role-scope': r.scope_kind + ':' + r.scope_id });
        const info = el('div', { class: 'cfg-role-info' });
        const top = el('div', { class: 'row', style: 'gap:0.4rem' });
        top.appendChild(el('span', { class: 'cfg-pill scope' }, r.scope_kind));
        top.appendChild(el('strong', null, r.label));
        info.appendChild(top);
        info.appendChild(el('div', { class: 'muted', style: 'font-size:0.8rem' },
          (r.department_name || '') + ' · id: ' + r.scope_id));

        const eff = el('div', { class: 'cfg-role-eff' });
        if (r.effective_profile_id) {
          const ep = r.effective_profile || {};
          const pinned = r.direct_profile_id === r.effective_profile_id;
          eff.appendChild(el('span', { class: pinned ? 'cfg-pill ok' : 'cfg-pill inherit' },
            pinned ? ('Pinned: ' + r.effective_profile_id) : ('Inherited (' + r.inherited_from + '): ' + r.effective_profile_id)));
          eff.appendChild(el('div', { class: 'muted', style: 'font-size:0.78rem;margin-top:0.2rem' },
            (ep.provider || '?') + ' · ' + (ep.model || '?')
            + (ep.credential_ref ? (ep.credential_configured ? ' · key ok' : ' · missing ' + ep.credential_ref) : '')));
        } else {
          eff.appendChild(el('span', { class: 'cfg-pill warn' }, 'Unassigned'));
        }

        const ctrl = el('div', { class: 'cfg-role-ctrl' });
        const sel = el('select', { 'aria-label': 'Agent API for ' + r.label });
        fillProfileOptions(sel, r.direct_profile_id || r.effective_profile_id || '', '-- Select Agent API --');
        const assignBtn = el('button', { type: 'button', class: 'chip', 'data-model-assign': '1', disabled: !modelAssignEnabled }, 'Assign');
        const clearBtn = el('button', { type: 'button', class: 'chip', 'data-model-assign': '1', disabled: !modelAssignEnabled || !r.direct_profile_id }, 'Clear pin');
        const msg = el('span', { class: 'muted', style: 'font-size:0.78rem' });

        assignBtn.addEventListener('click', async () => {
          const pid = sel.value;
          if (!pid) { msg.textContent = 'Pick a profile.'; return; }
          msg.textContent = 'Saving…';
          try {
            await apiCmd('POST', '/api/v1/model-assignments', {
              scope_kind: r.scope_kind,
              scope_id: r.scope_id,
              profile_id: pid,
            }, 'desk-assign-' + r.scope_kind + '-' + r.scope_id);
            msg.textContent = 'Assigned.';
            await refreshRouting();
          } catch (e) {
            msg.textContent = e.message || String(e);
          }
        });
        clearBtn.addEventListener('click', async () => {
          msg.textContent = 'Clearing…';
          try {
            await apiCmd('DELETE', '/api/v1/model-assignments/' + encodeURIComponent(r.scope_kind) + '/' + encodeURIComponent(r.scope_id), null, 'desk-clear-' + r.scope_kind + '-' + r.scope_id);
            msg.textContent = 'Cleared.';
            await refreshRouting();
          } catch (e) {
            msg.textContent = e.message || String(e);
          }
        });

        ctrl.appendChild(sel);
        ctrl.appendChild(assignBtn);
        if (r.scope_kind !== 'company' || r.direct_profile_id) ctrl.appendChild(clearBtn);
        ctrl.appendChild(msg);

        row.appendChild(info);
        row.appendChild(eff);
        row.appendChild(ctrl);
        table.appendChild(row);
      });
      host.appendChild(table);

      const customSel = document.getElementById('custom-assign-profile');
      if (customSel) fillProfileOptions(customSel, customSel.value, '-- Select Agent API --');

      // Populate Routing Tester role/department selects
      const simDept = document.getElementById('routing-sim-dept');
      const simPos = document.getElementById('routing-sim-pos');
      if (simDept && !simDept.dataset.bound) {
        simDept.dataset.bound = '1';
      }
      if (simDept) {
        const prevD = simDept.value;
        simDept.innerHTML = '';
        simDept.appendChild(el('option', { value: '' }, '(none)'));
        roles.filter(r => r.scope_kind === 'department').forEach(d => {
          simDept.appendChild(el('option', { value: d.scope_id }, d.department_name + ' (' + d.scope_id + ')'));
        });
        if (prevD) simDept.value = prevD;
      }
      if (simPos) {
        const prevP = simPos.value;
        simPos.innerHTML = '';
        simPos.appendChild(el('option', { value: '' }, '(department default)'));
        roles.filter(r => r.scope_kind === 'position').forEach(p => {
          simPos.appendChild(el('option', { value: p.scope_id }, p.label + ' [' + p.department_name + ']'));
        });
        if (prevP) simPos.value = prevP;
      }
    }

    function renderRuntimeSettings() {
      const host = document.getElementById('settings-runtime-fields');
      if (!host) return;
      host.innerHTML = '';
      const editable = (state.settings || []).filter(i => i.editable);
      if (!editable.length) {
        host.appendChild(el('p', { class: 'muted' }, 'No runtime settings loaded (save owner token to load).'));
        return;
      }
      editable.forEach(item => {
        const wrap = el('div', { class: 'cfg-setting-row', 'data-setting-key': item.key });
        const meta = el('div', { class: 'cfg-setting-meta' });
        const top = el('div', { class: 'row', style: 'gap:0.4rem' });
        top.appendChild(el('strong', null, item.key));
        top.appendChild(el('span', { class: item.source === 'overlay' ? 'cfg-pill ok' : 'cfg-pill inherit' }, 'source: ' + item.source));
        if (item.restart_required) top.appendChild(el('span', { class: 'cfg-pill warn' }, 'restart required'));
        meta.appendChild(top);
        meta.appendChild(el('div', { class: 'muted', style: 'font-size:0.82rem' }, item.description + ' (default: ' + String(item.default) + ')'));

        const inputWrap = el('div', { class: 'cfg-setting-input' });
        const curVal = state.settingsDraft[item.key] !== undefined ? state.settingsDraft[item.key] : item.value;
        let input;
        if (item.type === 'bool') {
          const lbl = el('label', { class: 'cfg-check-pill' });
          input = el('input', { type: 'checkbox', checked: !!curVal, 'data-settings-pause': '1', disabled: !pauseEnabled });
          input.addEventListener('change', () => { state.settingsDraft[item.key] = !!input.checked; });
          lbl.appendChild(input);
          lbl.appendChild(document.createTextNode(curVal ? ' Enabled' : ' Disabled'));
          inputWrap.appendChild(lbl);
        } else if (item.type === 'enum' && Array.isArray(item.enum_values)) {
          input = el('select', { 'data-settings-pause': '1', disabled: !pauseEnabled });
          item.enum_values.forEach(v => input.appendChild(el('option', { value: v }, v)));
          input.value = String(curVal);
          input.addEventListener('change', () => { state.settingsDraft[item.key] = input.value; });
          inputWrap.appendChild(input);
        } else if (item.key === 'FS_CORP_DEFAULT_MODEL_PROFILE') {
          input = el('select', { 'data-settings-pause': '1', disabled: !pauseEnabled });
          fillProfileOptions(input, String(curVal || ''), '(none — use assignments)');
          input.addEventListener('change', () => { state.settingsDraft[item.key] = input.value; });
          inputWrap.appendChild(input);
        } else {
          input = el('input', {
            type: (item.type === 'int' || item.type === 'float') ? 'number' : 'text',
            step: item.type === 'float' ? 'any' : '1',
            value: curVal == null ? '' : String(curVal),
            'data-settings-pause': '1',
            disabled: !pauseEnabled,
          });
          if (item.min !== undefined) input.min = String(item.min);
          if (item.max !== undefined) input.max = String(item.max);
          input.addEventListener('input', () => { state.settingsDraft[item.key] = input.value; });
          inputWrap.appendChild(input);
        }

        if (item.source === 'overlay') {
          const resetBtn = el('button', { type: 'button', class: 'chip', 'data-settings-pause': '1', disabled: !pauseEnabled }, 'Reset');
          resetBtn.addEventListener('click', async () => {
            const st = document.getElementById('settings-runtime-status');
            try {
              await apiCmd('POST', '/api/v1/settings/reset', { keys: [item.key] }, 'desk-set-reset-' + item.key);
              if (st) st.textContent = 'Reset ' + item.key + ' to default/env.';
              await refreshSettingsOnly();
            } catch (e) {
              if (st) st.textContent = 'Reset failed: ' + (e.message || e);
            }
          });
          inputWrap.appendChild(resetBtn);
        }

        wrap.appendChild(meta);
        wrap.appendChild(inputWrap);
        host.appendChild(wrap);
      });
    }

    function renderSecrets() {
      const host = document.getElementById('settings-secrets-list');
      if (!host) return;
      host.innerHTML = '';
      if (!state.secrets.length) {
        host.appendChild(el('p', { class: 'muted' }, 'No secret status loaded.'));
        return;
      }
      state.secrets.forEach(s => {
        const row = el('div', { class: 'cfg-secret-row' });
        row.appendChild(el('code', null, s.name));
        row.appendChild(el('span', { class: s.configured ? 'cfg-pill ok' : 'cfg-pill off' }, s.configured ? 'configured' : 'missing'));
        host.appendChild(row);
      });
    }

    function renderHostReadonly() {
      const host = document.getElementById('settings-host-list');
      if (!host) return;
      host.innerHTML = '';
      const ro = (state.settings || []).filter(i => !i.editable);
      ro.forEach(item => {
        const card = el('div', { class: 'cfg-card' });
        card.appendChild(el('strong', null, item.key));
        card.appendChild(el('div', null, String(item.value || 'Not configured')));
        card.appendChild(el('div', { class: 'muted', style: 'font-size:0.82rem' }, item.description + ' · source: ' + item.source));
        host.appendChild(card);
      });
    }

    function renderFeeds() {
      const host = document.getElementById('settings-feeds-list');
      if (!host) return;
      host.innerHTML = '';
      if (!state.feeds.length) {
        host.appendChild(el('p', { class: 'muted' }, 'No market feed sources approved yet.'));
        return;
      }
      state.feeds.forEach(feed => {
        const card = el('div', { class: 'cfg-card' });
        card.appendChild(el('strong', null, feed.id));
        card.appendChild(el('div', { class: 'muted', style: 'font-size:0.82rem' }, feed.url + ' · status: ' + feed.status));
        const st = el('span', { class: 'muted', style: 'font-size:0.8rem' });
        const row = el('div', { class: 'row', style: 'margin-top:0.4rem' });
        if (feed.status === 'approved') {
          const pollBtn = el('button', { type: 'button', class: 'chip', 'data-settings-pause': '1', disabled: !pauseEnabled }, 'Poll');
          pollBtn.addEventListener('click', async () => {
            try {
              await apiCmd('POST', '/api/v1/feeds/' + encodeURIComponent(feed.id) + '/poll', {}, 'desk-feed-poll-' + feed.id);
              st.textContent = 'Polled.';
              await refreshFeedsOnly();
            } catch (e) { st.textContent = e.message || String(e); }
          });
          const pauseBtn = el('button', { type: 'button', class: 'chip', 'data-settings-pause': '1', disabled: !pauseEnabled }, 'Pause');
          pauseBtn.addEventListener('click', async () => {
            try {
              await apiCmd('POST', '/api/v1/feeds/' + encodeURIComponent(feed.id) + '/pause', {}, 'desk-feed-pause-' + feed.id);
              await refreshFeedsOnly();
            } catch (e) { st.textContent = e.message || String(e); }
          });
          row.appendChild(pollBtn);
          row.appendChild(pauseBtn);
        }
        if (feed.status !== 'revoked') {
          const revBtn = el('button', { type: 'button', class: 'chip', 'data-settings-pause': '1', disabled: !pauseEnabled }, 'Revoke');
          revBtn.addEventListener('click', async () => {
            try {
              await apiCmd('POST', '/api/v1/feeds/' + encodeURIComponent(feed.id) + '/revoke', {}, 'desk-feed-rev-' + feed.id);
              await refreshFeedsOnly();
            } catch (e) { st.textContent = e.message || String(e); }
          });
          row.appendChild(revBtn);
        }
        row.appendChild(st);
        card.appendChild(row);
        host.appendChild(card);
      });
    }

    function switchSettingsTab(tabId) {
      activeSettingsTab = tabId;
      document.querySelectorAll('[data-settings-tab]').forEach(btn => {
        btn.classList.toggle('active', btn.getAttribute('data-settings-tab') === tabId);
      });
      document.querySelectorAll('[data-settings-pane]').forEach(pane => {
        pane.hidden = pane.getAttribute('data-settings-pane') !== tabId;
      });
    }

    function switchApiSubtab(tabId) {
      activeApiSubtab = tabId || 'limits';
      document.querySelectorAll('[data-api-subtab]').forEach(btn => {
        btn.classList.toggle('active', btn.getAttribute('data-api-subtab') === activeApiSubtab);
      });
      document.querySelectorAll('[data-api-pane]').forEach(pane => {
        pane.hidden = pane.getAttribute('data-api-pane') !== activeApiSubtab;
      });
    }

    function bindStaticEvents() {
      document.querySelectorAll('[data-settings-tab]').forEach(btn => {
        btn.addEventListener('click', () => switchSettingsTab(btn.getAttribute('data-settings-tab')));
      });
      document.querySelectorAll('[data-api-subtab]').forEach(btn => {
        btn.addEventListener('click', () => switchApiSubtab(btn.getAttribute('data-api-subtab')));
      });
      document.querySelectorAll('[data-role-filter]').forEach(btn => {
        btn.addEventListener('click', () => {
          roleFilterKind = btn.getAttribute('data-role-filter') || 'all';
          document.querySelectorAll('[data-role-filter]').forEach(b => b.classList.toggle('active', b === btn));
          renderRoleMatrix();
        });
      });
      const searchEl = document.getElementById('role-routing-search');
      if (searchEl) {
        searchEl.addEventListener('input', () => {
          roleSearch = searchEl.value;
          renderRoleMatrix();
        });
      }

      const seedBtn = document.getElementById('agent-seed-defaults-btn');
      if (seedBtn) {
        seedBtn.addEventListener('click', async () => {
          const st = document.getElementById('agent-profile-form-status');
          try {
            const res = await apiCmd('POST', '/api/v1/model-profiles/seed-defaults', {}, 'desk-seed-models');
            const count = (res.result && res.result.created) || 0;
            if (st) st.textContent = 'Seeded ' + count + ' starter profile(s).';
            await refreshRouting();
          } catch (e) {
            if (st) st.textContent = 'Seed failed: ' + (e.message || e);
          }
        });
      }

      const resetFormBtn = document.getElementById('agent-profile-clear-btn');
      if (resetFormBtn) {
        resetFormBtn.addEventListener('click', () => fillProfileForm('', {}));
      }

      const profForm = document.getElementById('agent-profile-form');
      if (profForm) {
        profForm.addEventListener('submit', async ev => {
          ev.preventDefault();
          const st = document.getElementById('agent-profile-form-status');
          try {
            const id = document.getElementById('agent-profile-id').value.trim();
            const provider = document.getElementById('agent-profile-provider').value.trim();
            const model = document.getElementById('agent-profile-model').value.trim();
            const base_url = document.getElementById('agent-profile-base-url').value.trim();
            const credential_ref = document.getElementById('agent-profile-cred-ref').value.trim() || null;
            const centsRaw = document.getElementById('agent-profile-cents').value.trim();
            const maxTokRaw = document.getElementById('agent-profile-max-tokens').value.trim();
            const thinkingEl = document.getElementById('agent-profile-thinking');
            const budgetEl = document.getElementById('agent-profile-token-budget');
            const spendEl = document.getElementById('agent-profile-spend-limit');
            const headersRaw = document.getElementById('agent-profile-headers').value.trim();
            const payload = {
              id,
              label: document.getElementById('agent-profile-label').value.trim(),
              provider,
              model,
              base_url,
              credential_ref,
              thinking_level: thinkingEl ? thinkingEl.value : 'off',
              enabled: document.getElementById('agent-profile-enabled').checked,
              capabilities: checkedValues('agent-profile-caps'),
              allowed_data: checkedValues('agent-profile-data'),
              notes: document.getElementById('agent-profile-notes').value.trim(),
            };
            if (centsRaw !== '') payload.cents_per_1k_tokens = parseInt(centsRaw, 10);
            if (maxTokRaw !== '') payload.max_tokens = parseInt(maxTokRaw, 10);
            if (budgetEl && budgetEl.value.trim() !== '') payload.token_budget = parseInt(budgetEl.value.trim(), 10);
            if (spendEl && spendEl.value.trim() !== '') payload.spend_limit_usd = parseFloat(spendEl.value.trim());
            if (headersRaw) payload.headers = JSON.parse(headersRaw);
            await apiCmd('POST', '/api/v1/model-profiles', payload, 'desk-save-prof-' + id);
            if (st) st.textContent = 'Saved agent API profile "' + id + '".';
            await refreshRouting();
          } catch (e) {
            if (st) st.textContent = 'Save error: ' + (e.message || e);
          }
        });
      }

      const customAssignForm = document.getElementById('custom-role-assign-form');
      if (customAssignForm) {
        customAssignForm.addEventListener('submit', async ev => {
          ev.preventDefault();
          const st = document.getElementById('custom-assign-status');
          try {
            const scope_kind = document.getElementById('custom-assign-kind').value;
            const scope_id = document.getElementById('custom-assign-scope-id').value.trim();
            const profile_id = document.getElementById('custom-assign-profile').value;
            await apiCmd('POST', '/api/v1/model-assignments', { scope_kind, scope_id, profile_id }, 'desk-custom-assign');
            if (st) st.textContent = 'Assigned ' + profile_id + ' → ' + scope_kind + ':' + scope_id + '.';
            document.getElementById('custom-assign-scope-id').value = '';
            await refreshRouting();
          } catch (e) {
            if (st) st.textContent = 'Error: ' + (e.message || e);
          }
        });
      }

      const simForm = document.getElementById('routing-sim-form');
      if (simForm) {
        simForm.addEventListener('submit', async ev => {
          ev.preventDefault();
          const out = document.getElementById('routing-sim-result');
          if (out) out.textContent = 'Resolving…';
          try {
            const params = new URLSearchParams();
            const d = document.getElementById('routing-sim-dept').value;
            const p = document.getElementById('routing-sim-pos').value;
            const c = document.getElementById('routing-sim-cap').value;
            const cls = document.getElementById('routing-sim-class').value;
            if (d) params.set('department_id', d);
            if (p) params.set('position_id', p);
            if (c) params.set('capability', c);
            if (cls) params.set('classification', cls);
            const res = await apiFetch('/api/v1/model-routing/resolve?' + params.toString());
            if (out) {
              out.textContent = 'Resolved → ' + res.profile_id + ' (' + res.provider + ' / ' + res.model
                + ', source: ' + (res.benchmark_source || 'order')
                + ', key: ' + (res.credential_ref ? (res.credential_configured ? res.credential_ref + ' configured' : res.credential_ref + ' MISSING') : 'none')
                + ')';
            }
          } catch (e) {
            if (out) out.textContent = 'No eligible route: ' + (e.message || e);
          }
        });
      }

      const rtForm = document.getElementById('settings-runtime-form');
      if (rtForm) {
        rtForm.addEventListener('submit', async ev => {
          ev.preventDefault();
          const st = document.getElementById('settings-runtime-status');
          try {
            const updates = {};
            (state.settings || []).filter(i => i.editable).forEach(item => {
              let raw = state.settingsDraft[item.key];
              if (raw === undefined) return;
              if (item.type === 'int') raw = parseInt(String(raw), 10);
              else if (item.type === 'float') raw = parseFloat(String(raw));
              else if (item.type === 'bool') raw = !!raw;
              else raw = String(raw);
              if (raw !== item.value) updates[item.key] = raw;
            });
            if (!Object.keys(updates).length) {
              if (st) st.textContent = 'No runtime changes to save.';
              return;
            }
            await apiCmd('PATCH', '/api/v1/settings', { updates }, 'desk-settings-save');
            if (st) st.textContent = 'Saved ' + Object.keys(updates).length + ' runtime setting(s).';
            await refreshSettingsOnly();
          } catch (e) {
            if (st) st.textContent = 'Save error: ' + (e.message || e);
          }
        });
      }

      const resetAllBtn = document.getElementById('settings-reset-all-btn');
      if (resetAllBtn) {
        resetAllBtn.addEventListener('click', async () => {
          const st = document.getElementById('settings-runtime-status');
          if (!window.confirm('Reset all runtime setting overlays back to env/defaults?')) return;
          try {
            await apiCmd('POST', '/api/v1/settings/reset', { all_overlay: true }, 'desk-settings-reset-all');
            if (st) st.textContent = 'Reset all runtime overlays.';
            await refreshSettingsOnly();
          } catch (e) {
            if (st) st.textContent = 'Reset failed: ' + (e.message || e);
          }
        });
      }

      const autoAssignBtn = document.getElementById('agent-auto-assign-btn');
      if (autoAssignBtn) {
        autoAssignBtn.addEventListener('click', () => runAutoAssign(false));
      }
      const autoAssignOverwriteBtn = document.getElementById('agent-auto-assign-overwrite-btn');
      if (autoAssignOverwriteBtn) {
        autoAssignOverwriteBtn.addEventListener('click', () => runAutoAssign(true));
      }
      const repairModelsBtn = document.getElementById('agent-repair-models-btn');
      if (repairModelsBtn) {
        repairModelsBtn.addEventListener('click', async () => {
          const st = document.getElementById('agent-auto-assign-status');
          if (!state.modelAssignEnabled) {
            if (st) st.textContent = 'Repairing models requires model.assign scope.';
            return;
          }
          repairModelsBtn.disabled = true;
          if (st) st.textContent = 'Checking live provider catalogs & upgrading any retired models…';
          try {
            const res = await apiCmd('POST', '/api/v1/model-profiles/repair-retired', { live: true }, 'desk-repair-models');
            const out = res.result || res;
            if (st) st.textContent = out.detail || 'Checked model profiles.';
            await refresh();
          } catch (e) {
            if (st) st.textContent = 'Repair failed: ' + (e.message || e);
          } finally {
            repairModelsBtn.disabled = !state.modelAssignEnabled;
          }
        });
      }
      const syncKeysBtn = document.getElementById('agent-sync-keys-btn');
      if (syncKeysBtn) {
        syncKeysBtn.addEventListener('click', async () => {
          const st = document.getElementById('agent-auto-assign-status');
          if (st) st.textContent = 'Refreshing keys from API Manager vault…';
          await refreshRouting();
          if (onReloadAll) await onReloadAll();
          if (st) {
            const count = (state.activeKeys || []).length;
            st.textContent = count
              ? ('Synced ' + count + ' active API key(s) from API Manager / environment.')
              : 'No active API keys detected yet. Add a key in FS-Corporation API Manager and click Refresh keys.';
          }
        });
      }

      const feedForm = document.getElementById('settings-feed-approve-form');
      if (feedForm) {
        feedForm.addEventListener('submit', async ev => {
          ev.preventDefault();
          const st = document.getElementById('settings-feed-status');
          try {
            const id = document.getElementById('settings-feed-id').value.trim();
            const url = document.getElementById('settings-feed-url').value.trim();
            await apiCmd('POST', '/api/v1/feeds', { id, url }, 'desk-feed-approve-' + id);
            if (st) st.textContent = 'Approved feed ' + id + '.';
            document.getElementById('settings-feed-id').value = '';
            document.getElementById('settings-feed-url').value = '';
            await refreshFeedsOnly();
          } catch (e) {
            if (st) st.textContent = 'Approve failed: ' + (e.message || e);
          }
        });
      }
    }

    async function refreshRouting() {
      const [mpRes, maRes, secRes, usageRes] = await Promise.all([
        apiFetch('/api/v1/model-profiles').catch(() => null),
        apiFetch('/api/v1/model-assignments').catch(() => null),
        apiFetch('/api/v1/settings/secrets-status').catch(() => null),
        apiFetch('/api/v1/model-usage?limit=10').catch(() => null),
      ]);
      if (mpRes) {
        state.profiles = mpRes.profiles || [];
        state.activeKeys = mpRes.active_keys || [];
        state.presets = mpRes.presets || [];
        state.providers = mpRes.providers || [];
        if (mpRes.capabilities_catalog) state.capabilities = mpRes.capabilities_catalog;
        if (mpRes.data_classifications) state.dataClasses = mpRes.data_classifications;
      }
      state.usageByProfile = {};
      if (usageRes && Array.isArray(usageRes.by_profile)) {
        usageRes.by_profile.forEach((u) => { state.usageByProfile[u.profile_id] = u; });
      }
      if (maRes) state.assignments = maRes;
      if (secRes) state.secrets = secRes.secrets || [];
      renderActiveKeysBanner();
      renderSpendLimitsGrid();
      populatePresetBar();
      populateProviderSelect();
      renderProfilesList();
      renderRoleMatrix();
      renderSecrets();
      setScopes({ pause: pauseEnabled, modelAssign: modelAssignEnabled, enroll: enrollEnabled });
    }

    async function refreshSettingsOnly() {
      const [setRes, secRes] = await Promise.all([
        apiFetch('/api/v1/settings').catch(() => null),
        apiFetch('/api/v1/settings/secrets-status').catch(() => null),
      ]);
      if (setRes) {
        state.settings = setRes.items || [];
        state.settingsDraft = {};
        state.settings.forEach(i => { state.settingsDraft[i.key] = i.value; });
      }
      if (secRes) state.secrets = secRes.secrets || [];
      renderRuntimeSettings();
      renderSecrets();
      renderHostReadonly();
      setScopes({ pause: pauseEnabled, modelAssign: modelAssignEnabled, enroll: enrollEnabled });
    }

    async function refreshFeedsOnly() {
      const feedRes = await apiFetch('/api/v1/feeds').catch(() => null);
      if (feedRes) state.feeds = feedRes.feeds || [];
      renderFeeds();
      setScopes({ pause: pauseEnabled, modelAssign: modelAssignEnabled, enroll: enrollEnabled });
    }

    async function refresh() {
      const [mpRes, maRes, setRes, secRes, feedRes, usageRes] = await Promise.all([
        apiFetch('/api/v1/model-profiles').catch(() => null),
        apiFetch('/api/v1/model-assignments').catch(() => null),
        apiFetch('/api/v1/settings').catch(() => null),
        apiFetch('/api/v1/settings/secrets-status').catch(() => null),
        apiFetch('/api/v1/feeds').catch(() => null),
        apiFetch('/api/v1/model-usage?limit=10').catch(() => null),
      ]);
      if (mpRes) {
        state.profiles = mpRes.profiles || [];
        state.activeKeys = mpRes.active_keys || [];
        state.presets = mpRes.presets || [];
        state.providers = mpRes.providers || [];
        if (mpRes.capabilities_catalog) state.capabilities = mpRes.capabilities_catalog;
        if (mpRes.data_classifications) state.dataClasses = mpRes.data_classifications;
      }
      state.usageByProfile = {};
      if (usageRes && Array.isArray(usageRes.by_profile)) {
        usageRes.by_profile.forEach((u) => { state.usageByProfile[u.profile_id] = u; });
      }
      if (maRes) state.assignments = maRes;
      if (setRes) {
        state.settings = setRes.items || [];
        state.settingsDraft = {};
        state.settings.forEach(i => { state.settingsDraft[i.key] = i.value; });
      }
      if (secRes) state.secrets = secRes.secrets || [];
      if (feedRes) state.feeds = feedRes.feeds || [];

      renderActiveKeysBanner();
      renderSpendLimitsGrid();
      populatePresetBar();
      populateProviderSelect();
      if (!document.getElementById('agent-profile-caps').children.length) {
        renderCheckboxes('agent-profile-caps', state.capabilities, ['text', 'code_review'], 'cap');
        renderCheckboxes('agent-profile-data', state.dataClasses, ['public'], 'dataclass');
      }
      renderProfilesList();
      renderRoleMatrix();
      renderRuntimeSettings();
      renderSecrets();
      renderHostReadonly();
      renderFeeds();
      setScopes({ pause: pauseEnabled, modelAssign: modelAssignEnabled, enroll: enrollEnabled });
    }

    bindStaticEvents();
    switchSettingsTab('runtime');
    switchApiSubtab('limits');

    return { refresh, setScopes, switchSettingsTab, switchApiSubtab };
  }

  global.FSSettingsUI = { create };
})(window);
