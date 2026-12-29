/* FS-Corporation — AI Recruiting Office UI Controller
 * Generates, customizes (name, sprite appearance, personality traits, skills, opening),
 * and hires AI-synthesized job candidates using the best available active AI model.
 * Fails closed when no AI API connection is active or caller lacks organization.write.
 */
(function (global) {
  'use strict';

  function esc(val) {
    return String(val == null ? '' : val);
  }

  function splitCsv(raw) {
    return String(raw || '')
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
  }

  function createRecruitingUI(opts) {
    const getHeaders = opts.getHeaders || (() => ({}));
    const onReloadAll = opts.onReloadAll || (() => {});
    const onJumpToRoom = opts.onJumpToRoom || (() => {});

    const state = {
      canWrite: false,
      apiConnected: false,
      bestModel: null,
      availableModels: [],
      openings: [],
      minOperatingOpenings: [],
      minVacantCount: 0,
      totalDepartments: 0,
      operatingDepartments: 0,
      candidates: [],
      spriteSets: [],
      editingId: null,
      draft: null,
      statusFilter: 'draft', // 'draft' | 'hired' | 'all'
    };

    async function apiJson(path, init) {
      const hdrs = Object.assign({}, getHeaders(), (init && init.headers) || {});
      const res = await fetch(path, Object.assign({ credentials: 'same-origin' }, init || {}, { headers: hdrs }));
      const text = await res.text();
      let body = {};
      try { body = text ? JSON.parse(text) : {}; } catch (_) { body = { detail: text }; }
      if (!res.ok) {
        const msg = (body && (body.detail || body.message)) || text || res.statusText;
        throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
      }
      return body;
    }

    async function apiCmd(method, path, payload, prefix) {
      return apiJson(path, {
        method,
        headers: {
          'Content-Type': 'application/json',
          'Idempotency-Key': (prefix || 'rec') + '-' + Date.now() + '-' + Math.random().toString(36).slice(2, 7),
        },
        body: JSON.stringify({ payload: payload || {} }),
      });
    }

    function syncGate() {
      const badge = document.getElementById('recruiting-model-badge');
      const gateNotice = document.getElementById('recruiting-gate-notice');
      const genBtn = document.getElementById('recruiting-generate-btn');
      const quickAllBtn = document.getElementById('recruiting-quick-hire-all-btn');
      const fillAllOpenBtn = document.getElementById('recruiting-fill-all-open-btn');
      const opSummary = document.getElementById('recruiting-operating-summary');
      const ready = Boolean(state.apiConnected && state.bestModel);
      if (badge) {
        if (ready) {
          badge.className = 'desk-badge ok';
          badge.textContent = `Best AI Model: ${state.bestModel.profile_id} (${state.bestModel.model || state.bestModel.provider})`;
        } else {
          badge.className = 'desk-badge warn';
          badge.textContent = 'No active AI API — Recruiting locked';
        }
      }
      if (gateNotice) {
        if (!state.canWrite) {
          gateNotice.hidden = false;
          gateNotice.textContent = 'Read-only access: generating, customizing, and hiring candidates requires organization.write (Admin / CEO).';
        } else if (!ready) {
          gateNotice.hidden = false;
          gateNotice.textContent = 'Connect an active AI agent API key in API Manager or Agent APIs & Limits (with available $ USD spend allowance) to auto-generate AI candidates.';
        } else {
          gateNotice.hidden = true;
        }
      }
      if (genBtn) {
        genBtn.disabled = !(state.canWrite && ready);
      }
      if (quickAllBtn) {
        const vac = Number(state.minVacantCount || 0);
        const tot = Number(state.totalDepartments || 0);
        const draftDepts = new Set(
          (state.candidates || [])
            .filter((c) => c.status === 'draft' || c.status === 'applicant')
            .map((c) => String(c.target_department_id || '').toLowerCase())
        );
        const allCoveredByDrafts = vac > 0 && (state.minOperatingOpenings || []).every((o) =>
          draftDepts.has(String(o.department_id || '').toLowerCase())
        );
        if (tot > 0 && vac === 0) {
          quickAllBtn.textContent = `All ${tot} Operating Seats Filled ✓`;
          quickAllBtn.disabled = true;
        } else {
          quickAllBtn.textContent = vac > 0
            ? `Quick Hire All Available Seats (${vac})`
            : 'Quick Hire All Available Seats';
          quickAllBtn.disabled = !(state.canWrite && vac > 0 && (ready || allCoveredByDrafts));
        }
      }
      if (fillAllOpenBtn) {
        const totalVac = (state.openings || []).filter((o) => o.vacant !== false).length;
        if (totalVac === 0) {
          fillAllOpenBtn.textContent = 'All Open Positions Filled ✓';
          fillAllOpenBtn.disabled = true;
        } else {
          fillAllOpenBtn.textContent = `Fill All Open Positions (${totalVac})`;
          fillAllOpenBtn.disabled = !state.canWrite;
        }
      }
      if (opSummary) {
        const vac = Number(state.minVacantCount || 0);
        const tot = Number(state.totalDepartments || 0);
        const op = Number(state.operatingDepartments || 0);
        if (tot > 0) {
          opSummary.textContent = vac > 0
            ? `${op}/${tot} departments operating · hires the best candidate for each of the ${vac} remaining department head seats`
            : `All ${tot}/${tot} departments have seated Department Heads operating`;
        } else {
          opSummary.textContent = '';
        }
      }
    }

    function populateModelsSelect() {
      const sel = document.getElementById('recruiting-model-select');
      if (!sel) return;
      const prev = sel.value;
      sel.innerHTML = '';
      const autoOpt = document.createElement('option');
      autoOpt.value = '';
      autoOpt.textContent = state.bestModel
        ? `Auto — ${state.bestModel.profile_id} (with failover)`
        : 'Auto — Best Available (Failover)';
      sel.appendChild(autoOpt);
      (state.availableModels || []).forEach((m) => {
        const opt = document.createElement('option');
        opt.value = m.profile_id;
        opt.textContent = `${m.profile_id} (${m.model || m.provider})`;
        if (prev && prev === m.profile_id) opt.selected = true;
        sel.appendChild(opt);
      });
    }

    function populateOpeningsSelect(selectEl, selectedDept, selectedPos, includeAny) {
      if (!selectEl) return;
      selectEl.innerHTML = '';
      if (includeAny) {
        const anyOpt = document.createElement('option');
        anyOpt.value = '';
        anyOpt.textContent = 'Any open role across company (auto-select best openings)';
        selectEl.appendChild(anyOpt);
      }
      (state.openings || []).forEach((op) => {
        const opt = document.createElement('option');
        const isHead = Boolean(op.is_head || op.kind === 'vacant_head');
        const isVacant = op.vacant !== undefined ? Boolean(op.vacant) : (op.filled_count === 0);
        const count = op.incumbent_count != null ? op.incumbent_count : (op.filled_count || 0);
        const val = `${op.department_id}||${op.position_id}||${isHead ? '1' : '0'}`;
        opt.value = val;
        const tag = isHead && isVacant ? '[Vacant Head]' : isVacant ? '[Open Seat]' : `[Team +1 · ${count} seated]`;
        opt.textContent = `${op.department_name} — ${op.title} ${tag}`;
        if (selectedPos && op.position_id === selectedPos) opt.selected = true;
        else if (!selectedPos && selectedDept && op.department_id === selectedDept && !selectEl.value) opt.selected = true;
        selectEl.appendChild(opt);
      });
    }

    function parseOpeningValue(val) {
      if (!val) return { department_id: null, position_id: null, is_head: false };
      const parts = val.split('||');
      return {
        department_id: parts[0] || null,
        position_id: parts[1] || null,
        is_head: parts[2] === '1',
      };
    }

    function findSpriteSpec(setId) {
      const sets = state.spriteSets || [];
      return sets.find((s) => s.id === setId) || sets[0] || {
        id: 'executive',
        body: ['tailored', 'round', 'square'],
        allowed_palettes: ['cosmic', 'gold', 'emerald', 'aurora'],
        layers: { eyewear: ['glasses', 'visor'], headwear: ['none', 'cap'], badge: ['star', 'pin'] },
      };
    }

    function renderCandidateCards() {
      const host = document.getElementById('recruiting-candidates-grid');
      if (!host) return;
      host.innerHTML = '';
      const filtered = (state.candidates || []).filter((c) => {
        if (state.statusFilter === 'all') return true;
        if (state.statusFilter === 'applicant' || state.statusFilter === 'draft') return c.status === 'draft' || c.status === 'applicant';
        return c.status === state.statusFilter;
      });
      if (!filtered.length) {
        const empty = document.createElement('div');
        empty.className = 'cfg-card muted';
        empty.textContent = (state.statusFilter === 'draft' || state.statusFilter === 'applicant')
          ? 'No active applicants yet. Pick an opening above and click "Generate AI Candidates" to synthesize tailored applicants.'
          : 'No candidates in this view.';
        host.appendChild(empty);
        return;
      }

      filtered.forEach((cand) => {
        const card = document.createElement('div');
        card.className = 'rec-cand-card' + (state.editingId === cand.id ? ' is-editing' : '');
        card.setAttribute('data-candidate-id', cand.id);

        const top = document.createElement('div');
        top.className = 'rec-cand-top';

        const portraitWrap = document.createElement('div');
        portraitWrap.className = 'rec-cand-portrait';
        if (global.FSWorldSprites) {
          portraitWrap.appendChild(global.FSWorldSprites.renderPortraitSvg({
            employee_id: cand.id,
            display_name: cand.display_name,
            sprite: cand.sprite || null,
          }, { size: 72, reducedMotion: true }));
        }
        top.appendChild(portraitWrap);

        const info = document.createElement('div');
        info.style.minWidth = '0';
        info.style.flex = '1';
        const titleRow = document.createElement('div');
        titleRow.className = 'desk-item-title';
        const nm = document.createElement('strong');
        nm.textContent = cand.display_name;
        titleRow.appendChild(nm);
        const stBadge = document.createElement('span');
        stBadge.className = 'desk-badge ' + (cand.status === 'hired' ? 'ok' : cand.status === 'dismissed' ? 'neutral' : 'info');
        stBadge.textContent = cand.status;
        titleRow.appendChild(stBadge);
        info.appendChild(titleRow);

        const headLine = document.createElement('div');
        headLine.className = 'desk-item-meta';
        headLine.textContent = cand.headline || `${cand.seniority || 'mid'} specialist`;
        info.appendChild(headLine);

        const targetLine = document.createElement('div');
        targetLine.className = 'desk-item-meta';
        targetLine.style.color = '#93c5fd';
        targetLine.textContent = `Target: ${cand.target_position_id || cand.target_department_id || 'Open role'} · ${cand.seniority || 'mid'}`;
        info.appendChild(targetLine);
        top.appendChild(info);
        card.appendChild(top);

        const bioText = cand.background || cand.bio || '';
        if (bioText) {
          const bio = document.createElement('p');
          bio.className = 'rec-cand-bio';
          bio.textContent = bioText;
          card.appendChild(bio);
        }

        // Personality traits
        if ((cand.personality_traits || []).length) {
          const tRow = document.createElement('div');
          tRow.className = 'hq-trait-row';
          cand.personality_traits.forEach((tr) => {
            const p = document.createElement('span');
            p.className = 'hq-trait-pill';
            p.textContent = tr;
            tRow.appendChild(p);
          });
          card.appendChild(tRow);
        }

        // Skills
        if ((cand.skills || []).length) {
          const sRow = document.createElement('div');
          sRow.className = 'hq-trait-row';
          cand.skills.forEach((sk) => {
            const p = document.createElement('span');
            p.className = 'hq-trait-pill is-skill';
            p.textContent = sk;
            sRow.appendChild(p);
          });
          card.appendChild(sRow);
        }

        const metaFoot = document.createElement('div');
        metaFoot.className = 'desk-item-meta';
        const genModel = cand.generated_by_profile_id || cand.generated_by_profile || cand.generated_by_model || '';
        metaFoot.textContent = [
          cand.communication_style ? `Style: ${cand.communication_style}` : '',
          cand.work_style ? `Work: ${cand.work_style}` : '',
          genModel ? `Model: ${genModel}` : '',
        ].filter(Boolean).join(' · ');
        card.appendChild(metaFoot);

        const actions = document.createElement('div');
        actions.className = 'row';
        actions.style.margin = '0.45rem 0 0';

        if (cand.status === 'draft' || cand.status === 'applicant') {
          const customBtn = document.createElement('button');
          customBtn.type = 'button';
          customBtn.className = 'chip active';
          customBtn.textContent = 'Customize & Hire';
          customBtn.disabled = !state.canWrite;
          customBtn.addEventListener('click', () => openCustomizer(cand));
          actions.appendChild(customBtn);

          const quickHireBtn = document.createElement('button');
          quickHireBtn.type = 'button';
          quickHireBtn.className = 'chip chip-success';
          quickHireBtn.textContent = 'Quick Hire';
          quickHireBtn.disabled = !state.canWrite;
          quickHireBtn.addEventListener('click', () => hireCandidateDirect(cand));
          actions.appendChild(quickHireBtn);

          const disBtn = document.createElement('button');
          disBtn.type = 'button';
          disBtn.className = 'chip';
          disBtn.textContent = 'Dismiss';
          disBtn.disabled = !state.canWrite;
          disBtn.addEventListener('click', async () => {
            try {
              await apiCmd('POST', '/api/v1/recruiting/candidates/' + encodeURIComponent(cand.id) + '/dismiss', {}, 'rec-dis');
              if (state.editingId === cand.id) closeCustomizer();
              await refresh();
            } catch (e) {
              setStatus('Dismiss error: ' + e.message);
            }
          });
          actions.appendChild(disBtn);
        } else if (cand.status === 'hired' && cand.hired_employee_id) {
          const jumpBtn = document.createElement('button');
          jumpBtn.type = 'button';
          jumpBtn.className = 'chip chip-success';
          jumpBtn.textContent = `Hired (${cand.hired_employee_id}) · View in 3D HQ`;
          jumpBtn.addEventListener('click', () => onJumpToRoom(cand.target_department_id, cand.hired_employee_id));
          actions.appendChild(jumpBtn);
        }
        card.appendChild(actions);
        host.appendChild(card);
      });
    }

    function setStatus(msg) {
      const el = document.getElementById('recruiting-status');
      if (el) el.textContent = msg || '';
    }

    function closeCustomizer() {
      state.editingId = null;
      state.draft = null;
      const box = document.getElementById('recruiting-customizer');
      if (box) box.hidden = true;
      renderCandidateCards();
    }

    function openCustomizer(cand) {
      state.editingId = cand.id;
      const sp = cand.sprite || {};
      const spec = findSpriteSpec(sp.sprite_set);
      state.draft = {
        display_name: cand.display_name || '',
        headline: cand.headline || '',
        background: cand.background || cand.bio || '',
        seniority: cand.seniority || 'mid',
        personality_traits: (cand.personality_traits || []).slice(),
        skills: (cand.skills || []).slice(),
        communication_style: cand.communication_style || '',
        work_style: cand.work_style || '',
        target_department_id: cand.target_department_id || '',
        target_position_id: cand.target_position_id || '',
        sprite: {
          sprite_set: sp.sprite_set || spec.id,
          body: sp.body || (spec.body && spec.body[0]) || 'round',
          palette: sp.palette || (spec.allowed_palettes && spec.allowed_palettes[0]) || 'cosmic',
          accessories: Object.assign({}, sp.accessories && !Array.isArray(sp.accessories) ? sp.accessories : {}),
        },
      };

      const box = document.getElementById('recruiting-customizer');
      if (!box) return;
      box.hidden = false;

      const setVal = (id, v) => { const n = document.getElementById(id); if (n) n.value = v == null ? '' : String(v); };
      setVal('rec-edit-name', state.draft.display_name);
      setVal('rec-edit-headline', state.draft.headline);
      setVal('rec-edit-bio', state.draft.background);
      setVal('rec-edit-seniority', state.draft.seniority);
      setVal('rec-edit-traits', state.draft.personality_traits.join(', '));
      setVal('rec-edit-skills', state.draft.skills.join(', '));
      setVal('rec-edit-comm', state.draft.communication_style);
      setVal('rec-edit-work', state.draft.work_style);

      const openSel = document.getElementById('rec-edit-opening');
      populateOpeningsSelect(openSel, state.draft.target_department_id, state.draft.target_position_id, false);
      const headChk = document.getElementById('rec-edit-head');
      if (headChk) {
        const parsed = parseOpeningValue(openSel ? openSel.value : '');
        headChk.checked = parsed.is_head;
      }

      renderSpritePickers();
      renderLivePortrait();
      renderCandidateCards();
      box.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }

    function renderLivePortrait() {
      const host = document.getElementById('rec-preview-portrait');
      if (!host || !state.draft || !global.FSWorldSprites) return;
      host.innerHTML = '';
      host.appendChild(global.FSWorldSprites.renderPortraitSvg({
        employee_id: state.editingId || 'candidate',
        display_name: state.draft.display_name || 'Candidate',
        sprite: state.draft.sprite,
      }, { size: 118, reducedMotion: false }));
    }

    function renderSpritePickers() {
      const host = document.getElementById('rec-sprite-controls');
      if (!host || !state.draft) return;
      host.innerHTML = '';
      const sets = state.spriteSets || [];
      const spec = findSpriteSpec(state.draft.sprite.sprite_set);
      if (spec.body && spec.body.length && !spec.body.includes(state.draft.sprite.body)) {
        state.draft.sprite.body = spec.body[0];
      }
      if (spec.allowed_palettes && spec.allowed_palettes.length && !spec.allowed_palettes.includes(state.draft.sprite.palette)) {
        state.draft.sprite.palette = spec.allowed_palettes[0];
      }

      const addPicker = (labelText, items, current, onPick) => {
        if (!items || !items.length) return;
        const row = document.createElement('div');
        row.className = 'hq-studio-row';
        const lbl = document.createElement('span');
        lbl.className = 'hq-studio-label';
        lbl.textContent = labelText;
        row.appendChild(lbl);
        const chips = document.createElement('div');
        chips.className = 'row';
        items.forEach((val) => {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'chip' + (current === val ? ' active' : '');
          btn.textContent = val;
          btn.addEventListener('click', () => {
            onPick(val);
            renderSpritePickers();
            renderLivePortrait();
          });
          chips.appendChild(btn);
        });
        row.appendChild(chips);
        host.appendChild(row);
      };

      if (sets.length) {
        addPicker('Sprite set', sets.map((s) => s.id), state.draft.sprite.sprite_set, (v) => {
          state.draft.sprite.sprite_set = v;
          state.draft.sprite.accessories = {};
        });
      }
      addPicker('Body style', spec.body || ['round'], state.draft.sprite.body, (v) => {
        state.draft.sprite.body = v;
      });
      addPicker('Color palette', spec.allowed_palettes || ['cosmic'], state.draft.sprite.palette, (v) => {
        state.draft.sprite.palette = v;
      });
      Object.keys(spec.layers || {}).forEach((layerName) => {
        const optsList = ['none'].concat(spec.layers[layerName] || []);
        const cur = (state.draft.sprite.accessories && state.draft.sprite.accessories[layerName]) || 'none';
        addPicker(layerName, optsList, cur, (v) => {
          if (!state.draft.sprite.accessories) state.draft.sprite.accessories = {};
          if (v === 'none') delete state.draft.sprite.accessories[layerName];
          else state.draft.sprite.accessories[layerName] = v;
        });
      });
    }

    function collectCustomizerPayload() {
      const openSel = document.getElementById('rec-edit-opening');
      const parsed = parseOpeningValue(openSel ? openSel.value : '');
      const headChk = document.getElementById('rec-edit-head');
      return {
        display_name: (document.getElementById('rec-edit-name')?.value || '').trim(),
        headline: (document.getElementById('rec-edit-headline')?.value || '').trim(),
        background: (document.getElementById('rec-edit-bio')?.value || '').trim(),
        personality_traits: splitCsv(document.getElementById('rec-edit-traits')?.value),
        skills: splitCsv(document.getElementById('rec-edit-skills')?.value),
        communication_style: (document.getElementById('rec-edit-comm')?.value || '').trim(),
        work_style: (document.getElementById('rec-edit-work')?.value || '').trim(),
        target_department_id: parsed.department_id || (state.draft && state.draft.target_department_id) || undefined,
        target_position_id: parsed.position_id || (state.draft && state.draft.target_position_id) || undefined,
        assign_as_head: Boolean(headChk && headChk.checked),
        sprite: state.draft ? state.draft.sprite : undefined,
      };
    }

    async function hireCandidateDirect(cand, customOverrides) {
      const stEl = document.getElementById('rec-edit-status');
      setStatus(`Hiring ${cand.display_name}…`);
      if (stEl) stEl.textContent = 'Hiring…';
      try {
        const payload = Object.assign({
          target_department_id: cand.target_department_id,
          target_position_id: cand.target_position_id,
          assign_as_head: Boolean(cand.assign_as_head),
        }, customOverrides || {});
        const wrapped = await apiCmd('POST', '/api/v1/recruiting/candidates/' + encodeURIComponent(cand.id) + '/hire', payload, 'rec-hire');
        const out = wrapped.result || wrapped;
        closeCustomizer();
        setStatus(`Hired ${cand.display_name} as ${(out.candidate && out.candidate.target_position_id) || cand.target_position_id} (${out.employee_id}) — now live in 3D HQ!`);
        await onReloadAll();
      } catch (err) {
        const msg = 'Hire failed: ' + (err.message || err);
        setStatus(msg);
        if (stEl) stEl.textContent = msg;
      }
    }

    function bindEvents() {
      const genForm = document.getElementById('recruiting-generate-form');
      if (genForm) {
        genForm.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const btn = document.getElementById('recruiting-generate-btn');
          const openVal = document.getElementById('recruiting-opening-select')?.value || '';
          const parsed = parseOpeningValue(openVal);
          const selectedModel = (document.getElementById('recruiting-model-select')?.value || '').trim();
          const count = parseInt(document.getElementById('recruiting-count')?.value || '3', 10) || 3;
          const focus = (document.getElementById('recruiting-focus')?.value || '').trim();
          if (btn) btn.disabled = true;
          const modelLabel = selectedModel || (state.bestModel ? state.bestModel.profile_id : 'best active model');
          setStatus(`Generating ${count} AI candidate(s) using ${modelLabel}…`);
          try {
            const payload = { count };
            if (parsed.department_id) payload.department_id = parsed.department_id;
            if (parsed.position_id) payload.position_id = parsed.position_id;
            if (focus) payload.focus_notes = focus;
            if (selectedModel) payload.profile_id = selectedModel;
            const wrapped = await apiCmd('POST', '/api/v1/recruiting/generate-candidates', payload, 'rec-gen');
            const out = wrapped.result || wrapped;
            const created = (out.candidates || []).length;
            const failCount = (out.failover_attempts || []).length;
            const failNote = failCount ? ` (auto-failed over after ${failCount} provider error${failCount > 1 ? 's' : ''})` : '';
            setStatus(`Generated ${created} applicant(s) via ${out.profile_id || out.model_profile_id || 'AI'} (${out.usage_tokens || out.tokens_used || 0} tokens)${failNote}. Click "Customize & Hire" on any candidate!`);
            await refresh();
          } catch (err) {
            setStatus('Generation failed: ' + (err.message || err));
          } finally {
            syncGate();
          }
        });
      }

      const quickAllBtn = document.getElementById('recruiting-quick-hire-all-btn');
      if (quickAllBtn) {
        quickAllBtn.addEventListener('click', async () => {
          const vac = Number(state.minVacantCount || 0);
          const selectedModel = (document.getElementById('recruiting-model-select')?.value || '').trim();
          const focus = (document.getElementById('recruiting-focus')?.value || '').trim();
          const genBtn = document.getElementById('recruiting-generate-btn');
          quickAllBtn.disabled = true;
          if (genBtn) genBtn.disabled = true;
          quickAllBtn.textContent = `Hiring Best Candidates for ${vac || 'All'} Seats…`;
          setStatus(`Selecting best applicants & generating elite AI Department Heads for all ${vac || 'remaining'} minimum operating seats…`);
          try {
            const payload = {};
            if (selectedModel) payload.profile_id = selectedModel;
            if (focus) payload.focus_notes = focus;
            const wrapped = await apiCmd('POST', '/api/v1/recruiting/quick-hire-all', payload, 'rec-hire-all');
            const out = wrapped.result || wrapped;
            if (out.already_staffed) {
              setStatus(out.message || 'All departments already have seated Department Heads operating.');
            } else {
              const parts = [];
              if (out.from_existing_applicants) parts.push(`${out.from_existing_applicants} top existing applicant${out.from_existing_applicants === 1 ? '' : 's'}`);
              if (out.ai_generated_count) parts.push(`${out.ai_generated_count} elite AI-generated head${out.ai_generated_count === 1 ? '' : 's'}`);
              const via = out.profile_id ? ` via ${out.profile_id} (${out.usage_tokens || 0} tokens)` : '';
              setStatus(
                `Hired ${out.hired_count} Department Head${out.hired_count === 1 ? '' : 's'} (${parts.join(' + ')})${via} — ${out.operating_departments}/${out.total_departments} departments are now active & live in 3D HQ!`
              );
            }
            await onReloadAll();
          } catch (err) {
            setStatus('Quick Hire All failed: ' + (err.message || err));
          } finally {
            await refresh();
          }
        });
      }

      const fillAllOpenBtn = document.getElementById('recruiting-fill-all-open-btn');
      if (fillAllOpenBtn) {
        fillAllOpenBtn.addEventListener('click', async () => {
          const focus = (document.getElementById('recruiting-focus')?.value || '').trim();
          const selectedModel = (document.getElementById('recruiting-model-select')?.value || '').trim();
          fillAllOpenBtn.disabled = true;
          fillAllOpenBtn.textContent = 'Filling All Open Positions…';
          setStatus('Filling every vacant head and team seat with onboarding certified…');
          try {
            const payload = { include_heads: true, include_dormant: true, use_ai: true, auto_certify_onboarding: true };
            if (selectedModel) payload.profile_id = selectedModel;
            if (focus) payload.focus_notes = focus;
            const wrapped = await apiCmd('POST', '/api/v1/recruiting/fill-all-open-positions', payload, 'rec-fill-all');
            const out = wrapped.result || wrapped;
            setStatus(out.detail || `Filled ${out.hired_count || 0} open positions.`);
            await onReloadAll();
          } catch (err) {
            setStatus('Fill All Open Positions failed: ' + (err.message || err));
          } finally {
            await refresh();
          }
        });
      }

      document.querySelectorAll('[data-rec-filter]').forEach((btn) => {
        btn.addEventListener('click', () => {
          state.statusFilter = btn.getAttribute('data-rec-filter') || 'draft';
          document.querySelectorAll('[data-rec-filter]').forEach((b) => b.classList.toggle('active', b === btn));
          renderCandidateCards();
        });
      });

      const saveBtn = document.getElementById('rec-save-btn');
      if (saveBtn) {
        saveBtn.addEventListener('click', async () => {
          if (!state.editingId) return;
          const stEl = document.getElementById('rec-edit-status');
          if (stEl) stEl.textContent = 'Saving customizations…';
          try {
            const payload = collectCustomizerPayload();
            await apiCmd('PATCH', '/api/v1/recruiting/candidates/' + encodeURIComponent(state.editingId), payload, 'rec-save');
            if (stEl) stEl.textContent = 'Customizations saved.';
            setStatus('Candidate profile & sprite updated.');
            await refresh();
          } catch (err) {
            if (stEl) stEl.textContent = err.message || String(err);
          }
        });
      }

      const hireBtn = document.getElementById('rec-hire-btn');
      if (hireBtn) {
        hireBtn.addEventListener('click', async () => {
          if (!state.editingId) return;
          const stEl = document.getElementById('rec-edit-status');
          if (stEl) stEl.textContent = 'Saving & hiring…';
          try {
            const payload = collectCustomizerPayload();
            const cand = state.candidates.find((c) => c.id === state.editingId) || { id: state.editingId, display_name: payload.display_name };
            await hireCandidateDirect(Object.assign({}, cand, payload), payload);
          } catch (err) {
            if (stEl) stEl.textContent = err.message || String(err);
          }
        });
      }

      const cancelBtn = document.getElementById('rec-cancel-btn');
      if (cancelBtn) cancelBtn.addEventListener('click', closeCustomizer);

      const openSel = document.getElementById('rec-edit-opening');
      if (openSel) {
        openSel.addEventListener('change', () => {
          const parsed = parseOpeningValue(openSel.value);
          const headChk = document.getElementById('rec-edit-head');
          if (headChk) headChk.checked = parsed.is_head;
        });
      }
    }

    async function refresh() {
      const hasAuth = Object.keys(getHeaders() || {}).length > 0 || Boolean(window.__FS_CORP_AUTH_READY__);
      if (!hasAuth) {
        syncGate();
        return;
      }
      try {
        const [opRes, candRes] = await Promise.all([
          apiJson('/api/v1/recruiting/openings').catch(() => null),
          apiJson('/api/v1/recruiting/candidates').catch(() => null),
        ]);
        if (opRes) {
          const vacant = opRes.vacant_openings || opRes.openings || [];
          const allPos = opRes.all_positions || [];
          const seen = new Set(vacant.map((o) => o.position_id));
          state.openings = vacant.concat(allPos.filter((p) => !seen.has(p.position_id)));
          state.minOperatingOpenings = opRes.minimum_operating_openings || [];
          state.minVacantCount = Number(opRes.minimum_operating_vacant_count != null ? opRes.minimum_operating_vacant_count : state.minOperatingOpenings.length);
          state.totalDepartments = Number(opRes.total_departments || (opRes.departments || []).length || 0);
          state.operatingDepartments = Number(opRes.operating_departments != null ? opRes.operating_departments : Math.max(0, state.totalDepartments - state.minVacantCount));
          state.bestModel = opRes.best_model || null;
          state.availableModels = opRes.available_models || (state.bestModel ? [state.bestModel] : []);
          const connObj = opRes.api_connection || {};
          state.apiConnected = Boolean((opRes.api_connected || connObj.connected) && state.bestModel);
          populateOpeningsSelect(document.getElementById('recruiting-opening-select'), null, null, true);
          populateModelsSelect();
        }
        if (candRes) {
          state.candidates = candRes.candidates || [];
        }
      } catch (_) {
        state.apiConnected = false;
      }
      syncGate();
      renderCandidateCards();
    }

    bindEvents();

    return {
      setCanWrite(flag) {
        state.canWrite = !!flag;
        syncGate();
        renderCandidateCards();
      },
      setSpriteSets(sets) {
        state.spriteSets = sets || [];
      },
      refresh,
    };
  }

  global.FSRecruitingUI = { create: createRecruitingUI };
})(window);
