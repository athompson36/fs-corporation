/* Collaborative Brainstorming Boardroom & Editable Meeting Summary / Dependencies Sidebar.
 * Supports calling meetings with ANY active employees (1-6 around the 3D Conference table),
 * live CEO interjections mid-discussion, attached local/GitHub repo context, AI plan synthesis,
 * inline editable projected budgets & tasks, one-click Approve & Start Project, and sending
 * required dependencies to the CEO Pending Decisions Inbox.
 */
window.createBoardroom = function (headers, world, loadActivity, onReloadAll) {
  const el = (id) => document.getElementById('meeting-' + id);
  const history = el('history');
  const panel = el('panel');
  const status = el('status');
  let writable = false;
  let running = null;
  let busy = false;
  let items = [];
  let sequence = 0;
  let lastTurn = '';
  let rendered = '';
  let renderedPlanKey = '';
  let allEmployees = [];
  let allDepartments = [];
  let selectedAttendees = new Set();
  let userCustomizedAttendees = false;
  let attendeeFilter = '';
  let editingLiveAttendees = false;
  let liveAttendeeDraft = new Set();
  let attachedRepo = null;
  let editablePlan = null;
  let editablePreflight = null;

  const selected = () => items.find((m) => m.id === history.value);

  function empIdOf(emp) {
    return String((emp && (emp.id || emp.employee_id)) || '').trim();
  }

  function activeRoster() {
    const seen = new Set();
    const out = [];
    for (const e of allEmployees) {
      const eid = empIdOf(e);
      if (!eid || seen.has(eid)) continue;
      if ((e.status || 'active') !== 'active') continue;
      seen.add(eid);
      out.push(Object.assign({}, e, { id: eid }));
    }
    return out;
  }

  function empTurnCount(m) {
    if (!m || !Array.isArray(m.turns)) return 0;
    return m.turns.filter((t) => !t.is_ceo).length;
  }

  function renderAttendeePicker() {
    const grid = el('attendees-grid');
    if (!grid) return;
    grid.replaceChildren();
    const activeEmps = activeRoster();
    if (!activeEmps.length) {
      grid.innerHTML = '<p class="muted" style="margin:0">No active employees staffed yet. Hire staff in AI Recruiting Office or Auto-Generate Workforce first.</p>';
      const cnt0 = el('attendee-count');
      if (cnt0) cnt0.textContent = '0 / 6 selected';
      return;
    }
    // Drop any IDs no longer in active roster
    const activeIds = new Set(activeEmps.map((e) => e.id));
    for (const id of Array.from(selectedAttendees)) {
      if (!activeIds.has(id)) selectedAttendees.delete(id);
    }

    // Auto-select sensible defaults ONCE before the user explicitly customizes selection
    if (!userCustomizedAttendees && !selectedAttendees.size) {
      const preferredDepts = ['engineering', 'product', 'quality', 'executive', 'art'];
      for (const did of preferredDepts) {
        const hit = activeEmps.find((e) => String(e.position_id || '').startsWith(did + ':') && !selectedAttendees.has(e.id));
        if (hit && selectedAttendees.size < 3) selectedAttendees.add(hit.id);
      }
      for (const e of activeEmps) {
        if (selectedAttendees.size >= Math.min(3, activeEmps.length)) break;
        selectedAttendees.add(e.id);
      }
    }

    const q = attendeeFilter.trim().toLowerCase();
    const visible = q
      ? activeEmps.filter((e) => {
          const hay = `${e.display_name || ''} ${e.id} ${e.position_id || ''}`.toLowerCase();
          return hay.includes(q);
        })
      : activeEmps;

    if (!visible.length) {
      grid.innerHTML = '<p class="muted" style="margin:0">No matching employees. Clear the filter to see all staff.</p>';
    } else {
      visible.forEach((emp) => {
        const parts = String(emp.position_id || '').split(':');
        const deptId = parts[0] || 'general';
        const roleTitle = parts[1] || '';
        const checked = selectedAttendees.has(emp.id);
        const chip = document.createElement('button');
        chip.type = 'button';
        chip.className = 'meet-emp-chip' + (checked ? ' is-selected' : '');
        chip.dataset.empId = emp.id;
        chip.dataset.deptId = deptId;
        chip.setAttribute('aria-pressed', checked ? 'true' : 'false');
        const checkSpan = document.createElement('span');
        checkSpan.className = 'meet-emp-check';
        checkSpan.textContent = checked ? '✓' : '+';
        const infoSpan = document.createElement('span');
        const nameEl = document.createElement('strong');
        nameEl.textContent = emp.display_name || emp.id;
        const metaEl = document.createElement('small');
        metaEl.textContent = roleTitle ? `${roleTitle} · ${deptId}` : deptId;
        infoSpan.append(nameEl, metaEl);
        chip.append(checkSpan, infoSpan);
        chip.onclick = () => {
          userCustomizedAttendees = true;
          if (selectedAttendees.has(emp.id)) {
            selectedAttendees.delete(emp.id);
          } else {
            if (selectedAttendees.size >= 6) {
              status.textContent = 'Up to 6 employees can sit around the Conference Room table.';
              return;
            }
            selectedAttendees.add(emp.id);
          }
          status.textContent = '';
          renderAttendeePicker();
        };
        grid.appendChild(chip);
      });
    }

    const cnt = el('attendee-count');
    if (cnt) cnt.textContent = `${selectedAttendees.size} / 6 selected`;
  }

  function renderLiveAttendeeEditor(m) {
    const box = el('live-attendees');
    if (!box) return;
    if (!editingLiveAttendees || !m || m.status !== 'open' || !writable) {
      box.hidden = true;
      return;
    }
    box.hidden = false;
    box.replaceChildren();
    const activeEmps = activeRoster();
    const hdr = document.createElement('div');
    hdr.className = 'meet-attendees-head';
    hdr.innerHTML = `<strong>Edit Live Meeting Attendees (${liveAttendeeDraft.size} / 6)</strong><small class="muted">Changes apply immediately at the 3D Conference Room table.</small>`;
    box.appendChild(hdr);

    const grid = document.createElement('div');
    grid.className = 'meet-attendees-grid';
    activeEmps.forEach((emp) => {
      const deptId = String(emp.position_id || '').split(':')[0] || 'general';
      const checked = liveAttendeeDraft.has(emp.id);
      const chip = document.createElement('button');
      chip.type = 'button';
      chip.className = 'meet-emp-chip' + (checked ? ' is-selected' : '');
      chip.dataset.liveEmpId = emp.id;
      chip.setAttribute('aria-pressed', checked ? 'true' : 'false');
      chip.innerHTML = `<span class="meet-emp-check">${checked ? '✓' : '+'}</span><span><strong>${emp.display_name || emp.id}</strong><small>${deptId}</small></span>`;
      chip.onclick = () => {
        if (liveAttendeeDraft.has(emp.id)) {
          liveAttendeeDraft.delete(emp.id);
        } else {
          if (liveAttendeeDraft.size >= 6) {
            status.textContent = 'Up to 6 employees can attend at once.';
            return;
          }
          liveAttendeeDraft.add(emp.id);
        }
        renderLiveAttendeeEditor(m);
      };
      grid.appendChild(chip);
    });
    box.appendChild(grid);

    const actions = document.createElement('div');
    actions.className = 'row';
    actions.style.marginTop = '0.45rem';
    const saveBtn = document.createElement('button');
    saveBtn.type = 'button';
    saveBtn.className = 'chip chip-success';
    saveBtn.id = 'meeting-save-attendees-btn';
    saveBtn.textContent = '✓ Save Attendees';
    saveBtn.disabled = busy || liveAttendeeDraft.size < 1;
    saveBtn.onclick = async () => {
      if (liveAttendeeDraft.size < 1) return;
      busy = true;
      draw();
      status.textContent = 'Updating Boardroom attendees…';
      try {
        await post('update_participants', { id: m.id, participants: Array.from(liveAttendeeDraft) });
        editingLiveAttendees = false;
        await loadActivity();
        await refresh();
        status.textContent = 'Boardroom attendees updated.';
      } catch (e) {
        status.textContent = e.message;
      } finally {
        busy = false;
        draw();
      }
    };
    const cancelBtn = document.createElement('button');
    cancelBtn.type = 'button';
    cancelBtn.className = 'chip';
    cancelBtn.textContent = 'Cancel';
    cancelBtn.onclick = () => { editingLiveAttendees = false; draw(); };
    actions.append(saveBtn, cancelBtn);
    box.appendChild(actions);
  }

  function renderAttachedRepo() {
    const box = el('repo-badge');
    if (!box) return;
    if (!attachedRepo) {
      box.innerHTML = '<span class="muted">No local folder or GitHub repo attached (optional)</span>';
      return;
    }
    const depsCnt = (attachedRepo.dependencies || []).length;
    box.innerHTML = '';
    const tag = document.createElement('span');
    tag.className = 'desk-badge ok';
    tag.textContent = `${attachedRepo.source === 'github_pat' ? 'GitHub' : 'Local'}: ${attachedRepo.full_name || attachedRepo.name || attachedRepo.key}${depsCnt ? ` · ${depsCnt} deps` : ''}`;
    const clr = document.createElement('button');
    clr.type = 'button';
    clr.className = 'chip';
    clr.textContent = 'Clear';
    clr.style.marginLeft = '0.4rem';
    clr.onclick = () => { attachedRepo = null; renderAttachedRepo(); };
    box.append(tag, clr);
  }

  function renderPlanSidebar(m) {
    const body = el('plan-editor');
    const approveBtn = el('approve-plan-btn');
    const queueBtn = el('queue-decisions-btn');
    const synthBtn = el('synthesize-btn');
    if (!body) return;

    if (synthBtn) synthBtn.disabled = !writable || !m || busy;

    if (!m) {
      editablePlan = null;
      editablePreflight = null;
      renderedPlanKey = '';
      body.innerHTML = '<p class="muted">Start a brainstorming meeting with any employees. Once ideas take shape, click <strong>Synthesize Plan &amp; Dependencies</strong> to generate editable projected budgets and one-click approvals here.</p>';
      if (approveBtn) approveBtn.disabled = true;
      if (queueBtn) queueBtn.disabled = true;
      return;
    }

    const planKey = `${m.id}:${m.synthesized_at || ''}:${m.approved_project_id || ''}:${m.queued_decision_id || ''}`;
    if (planKey !== renderedPlanKey) {
      renderedPlanKey = planKey;
      editablePlan = m.synthesized_plan ? JSON.parse(JSON.stringify(m.synthesized_plan)) : null;
      editablePreflight = m.synthesized_preflight || null;
    }

    if (!editablePlan) {
      body.innerHTML =
        '<p class="muted">Discuss the idea with your team (and jump in as CEO anytime!), then click <strong>Synthesize Plan &amp; Dependencies</strong> to build an editable project launch plan with projected department budgets.</p>';
      if (approveBtn) approveBtn.disabled = true;
      if (queueBtn) queueBtn.disabled = true;
      return;
    }

    body.replaceChildren();

    if (m.approved_project_id) {
      const done = document.createElement('div');
      done.className = 'wiz-success-banner';
      done.style.marginBottom = '0.65rem';
      done.innerHTML = `<strong>✓ Approved &amp; Started:</strong> Project <code>${m.approved_project_id}</code> is live and workers have been assigned.`;
      body.appendChild(done);
    } else if (m.queued_decision_id) {
      const qd = document.createElement('div');
      qd.className = 'wiz-warn-box';
      qd.style.marginBottom = '0.65rem';
      qd.innerHTML = `Queued in <strong>CEO Pending Decisions</strong> (<code>${m.queued_decision_id}</code>). You can still edit budgets below and approve directly here.`;
      body.appendChild(qd);
    }

    // Key Brainstorming Takeaways
    if ((editablePlan.summary_bullets || []).length) {
      const sumBox = document.createElement('div');
      sumBox.className = 'meet-summary-bullets';
      const sh = document.createElement('strong');
      sh.textContent = 'Brainstorming Summary';
      sumBox.appendChild(sh);
      const ul = document.createElement('ul');
      editablePlan.summary_bullets.forEach((b) => {
        const li = document.createElement('li');
        li.textContent = b;
        ul.appendChild(li);
      });
      sumBox.appendChild(ul);
      body.appendChild(sumBox);
    }

    // Editable Project Title, Slug & Brief
    const metaBox = document.createElement('div');
    metaBox.className = 'meet-plan-section';
    metaBox.innerHTML = `
      <label>Project title<input type="text" id="mp-title" /></label>
      <div class="cfg-grid-2">
        <label>Project ID<input type="text" id="mp-pid" /></label>
        <label>Domain<select id="mp-domain"><option value="software">Software</option><option value="hardware">Hardware</option></select></label>
      </div>
      <label>Project brief<textarea id="mp-brief" rows="2"></textarea></label>
    `;
    body.appendChild(metaBox);
    const titleEl = metaBox.querySelector('#mp-title');
    const pidEl = metaBox.querySelector('#mp-pid');
    const domEl = metaBox.querySelector('#mp-domain');
    const briefEl = metaBox.querySelector('#mp-brief');
    titleEl.value = editablePlan.title || '';
    pidEl.value = editablePlan.project_id || '';
    domEl.value = editablePlan.domain || 'software';
    briefEl.value = editablePlan.brief || '';
    titleEl.oninput = () => { editablePlan.title = titleEl.value; };
    pidEl.oninput = () => { editablePlan.project_id = pidEl.value.trim().toLowerCase().replace(/[^a-z0-9_-]+/g, '-'); };
    domEl.onchange = () => { editablePlan.domain = domEl.value; };
    briefEl.oninput = () => { editablePlan.brief = briefEl.value; };

    // Live Start Dependencies Checklist
    const pre = editablePreflight || {};
    const depSec = document.createElement('div');
    depSec.className = 'meet-plan-section';
    const dh = document.createElement('div');
    dh.className = 'meet-sec-head';
    dh.innerHTML = '<strong>Start Dependencies</strong><span class="desk-badge ok">Auto-Fulfill Ready</span>';
    depSec.appendChild(dh);
    (pre.checks || []).forEach((chk) => {
      const row = document.createElement('div');
      row.className = 'meet-dep-item ' + (chk.ok ? 'is-ok' : 'is-bad');
      const icon = chk.ok ? (chk.auto_fixable ? '⚡' : '✓') : '✕';
      row.innerHTML = `<span><strong>${icon} ${chk.label}</strong></span><small class="muted">${chk.detail}</small>`;
      depSec.appendChild(row);
    });
    body.appendChild(depSec);

    // Editable Projected Budgets per Department
    const budSec = document.createElement('div');
    budSec.className = 'meet-plan-section';
    const budHead = document.createElement('div');
    budHead.className = 'meet-sec-head';
    const totalEl = document.createElement('strong');
    const remainingCents = Number(pre.remaining_company_budget_cents || 500000);
    const updateTotal = () => {
      const tot = Object.values(editablePlan.department_budgets || {}).reduce((a, b) => a + Math.max(0, Number(b) || 0), 0);
      totalEl.textContent = `Total: $${(tot / 100).toFixed(2)} / $${(remainingCents / 100).toFixed(2)}`;
      totalEl.style.color = tot > remainingCents ? '#fda4af' : '#6ee7b7';
    };
    const bhTitle = document.createElement('strong');
    bhTitle.textContent = 'Projected Budgets ($ USD)';
    budHead.append(bhTitle, totalEl);
    budSec.appendChild(budHead);

    const deptInfoMap = {};
    (pre.departments || []).forEach((d) => { deptInfoMap[d.department_id] = d; });
    Object.keys(editablePlan.department_budgets || {}).forEach((did) => {
      const row = document.createElement('div');
      row.className = 'meet-budget-row';
      const info = deptInfoMap[did] || {};
      const label = document.createElement('div');
      const flags = [];
      if (info.dormant) flags.push('dormant → activate');
      if (info.head_seated === false) flags.push('vacant → auto-staff');
      label.innerHTML = `<strong>${info.name || did}</strong>${flags.length ? ` <small class="muted">(${flags.join(', ')})</small>` : ''}`;

      const inpWrap = document.createElement('div');
      inpWrap.className = 'meet-budget-input-wrap';
      const dollar = document.createElement('span');
      dollar.textContent = '$';
      const inp = document.createElement('input');
      inp.type = 'number';
      inp.min = '0';
      inp.step = '0.50';
      inp.value = ((Number(editablePlan.department_budgets[did] || 0)) / 100).toFixed(2);
      inp.oninput = () => {
        editablePlan.department_budgets[did] = Math.max(0, Math.round((parseFloat(inp.value) || 0) * 100));
        updateTotal();
      };
      inpWrap.append(dollar, inp);
      row.append(label, inpWrap);
      budSec.appendChild(row);
    });
    updateTotal();
    body.appendChild(budSec);

    // Editable Kickoff Tasks
    const taskSec = document.createElement('div');
    taskSec.className = 'meet-plan-section';
    const th = document.createElement('div');
    th.className = 'meet-sec-head';
    th.innerHTML = `<strong>Kickoff Tasks (${(editablePlan.tasks || []).length})</strong><small class="muted">Assigned &amp; started on approve</small>`;
    taskSec.appendChild(th);
    (editablePlan.tasks || []).forEach((t, idx) => {
      const trow = document.createElement('div');
      trow.className = 'meet-task-row';
      const tag = document.createElement('span');
      tag.className = 'rb-tag';
      tag.textContent = t.department_id;
      const tinp = document.createElement('input');
      tinp.type = 'text';
      tinp.value = t.title || '';
      tinp.oninput = () => { editablePlan.tasks[idx].title = tinp.value; };
      trow.append(tag, tinp);
      taskSec.appendChild(trow);
    });
    body.appendChild(taskSec);

    if (approveBtn) approveBtn.disabled = !writable || busy;
    if (queueBtn) queueBtn.disabled = !writable || busy;
  }

  function draw() {
    const open = items.find((m) => m.status === 'open');
    const m = selected();
    const empTurns = empTurnCount(m);
    el('toggle').textContent = open ? '● Live meeting' : 'Boardroom';
    el('form').hidden = !!m || !writable || !!open;
    const turnsEl = el('turns');
    if (turnsEl) turnsEl.hidden = !m;
    el('start').disabled = !writable || busy;
    el('resume').hidden = !writable || !m || m !== open || !!running || empTurns >= m.limit;
    el('end').hidden = !writable || !m || m !== open;

    const newBtn = el('new-btn');
    if (newBtn) {
      newBtn.hidden = !writable || (!m && !open);
      newBtn.disabled = busy;
      newBtn.textContent = open ? '+ End & New Brainstorming' : '+ New Brainstorming';
    }
    const editAttBtn = el('edit-attendees-btn');
    if (editAttBtn) {
      editAttBtn.hidden = !writable || !m || m !== open;
      editAttBtn.disabled = busy;
    }
    renderLiveAttendeeEditor(m);

    const ceoForm = el('ceo-form');
    if (ceoForm) {
      ceoForm.hidden = !writable || !m || m !== open;
      const sendBtn = el('ceo-send');
      if (sendBtn) sendBtn.disabled = busy || !!running;
    }

    el('summary').textContent = m
      ? (m.mode === 'brainstorm' ? 'Brainstorm · ' : `${m.project_id} · `)
        + m.names.join(' · ')
        + `  /  ${empTurns} of ${m.limit} employee turns · ${m.status}`
      : writable
        ? 'Call a collaborative brainstorming meeting with any employees — no pre-created project required.'
        : 'No recorded discussions yet.';

    const key = m ? [m.id, m.turns.length, m.status].join('/') : 'new';
    if (key !== rendered) {
      rendered = key;
      const log = el('turns');
      log.replaceChildren();
      if (m) {
        if (m.repository) {
          const rb = document.createElement('div');
          rb.className = 'meet-repo-banner';
          const dc = (m.repository.dependencies || []).length;
          rb.textContent = `Attached ${m.repository.source === 'github_pat' ? 'GitHub' : 'Local'} project: ${m.repository.name || m.repository.key}${dc ? ` (${dc} dependencies loaded as context)` : ''}`;
          log.appendChild(rb);
        }
        for (const turn of m.turns) {
          const row = document.createElement('article');
          row.className = turn.is_ceo ? 'meet-turn meet-turn-ceo' : 'meet-turn';
          const head = document.createElement('div');
          head.className = 'meet-turn-head';
          const label = document.createElement('strong');
          label.textContent = turn.name;
          const meta = document.createElement('small');
          meta.textContent =
            new Date(turn.at).toLocaleTimeString()
            + (turn.department_id ? ` · ${turn.department_id}` : '')
            + (turn.is_ceo ? ' · Owner prompt' : ` · ${turn.model || turn.resolved_model || turn.profile_id || 'AI'}`);
          head.append(label, meta);
          if (!turn.is_ceo && window.FSHqAudio) {
            const vp = window.FSHqAudio.getVoiceProfile({ employee_id: turn.employee_id, display_name: turn.name, department_id: turn.department_id }, turn.name);
            const spBtn = document.createElement('button');
            spBtn.type = 'button';
            spBtn.className = 'meet-turn-speak-btn';
            spBtn.textContent = '🔊';
            spBtn.title = `Listen to ${turn.name} (${vp.voiceName})`;
            spBtn.setAttribute('aria-label', `Listen to ${turn.name}`);
            spBtn.onclick = () => {
              if (window.FSHqAudio.getState().muted) window.FSHqAudio.setMuted(false);
              window.FSHqAudio.speakEmployee({
                employeeId: turn.employee_id,
                name: turn.name,
                departmentId: turn.department_id,
                text: turn.text,
                turnKey: `${m.id}:${turn.index}:replay`,
                force: true,
                interrupt: true,
                meeting: true,
              });
            };
            head.appendChild(spBtn);
          }
          const text = document.createElement('p');
          text.textContent = turn.text;
          row.append(head, text);
          log.appendChild(row);
        }
        if (m === open) {
          log.scrollTop = log.scrollHeight;
          if (log.parentElement) {
            log.parentElement.scrollTop = log.parentElement.scrollHeight;
          }
        }
      }
    }

    renderPlanSidebar(m);
  }

  async function refresh() {
    const seq = ++sequence;
    try {
      const res = await fetch('/api/v1/meetings', { headers: headers(), credentials: 'same-origin' });
      if (!res.ok) throw new Error('Discussion history unavailable.');
      const body = await res.json();
      if (seq !== sequence) return;
      const previous = history.value;
      const firstLoad = !history.options.length;
      const priorOpen = items.find((m) => m.status === 'open');
      items = body.items || [];
      const open = items.find((m) => m.status === 'open');
      const choices = items.map((m) =>
        new Option(
          (m.status === 'open' ? '● Live' : new Date(m.started_at).toLocaleString())
            + ' · '
            + (m.project_id || 'Brainstorm')
            + ' · '
            + m.topic,
          m.id
        )
      );
      if (!open) choices.unshift(new Option(writable ? '+ New brainstorming meeting' : 'Select a discussion', ''));
      const signature = choices.map((o) => o.value + o.text).join('\n');
      if (history.dataset.signature !== signature) {
        history.replaceChildren(...choices);
        history.dataset.signature = signature;
      }
      if (open && priorOpen?.id !== open.id) history.value = open.id;
      else if (items.some((m) => m.id === previous)) history.value = previous;
      else if (firstLoad && items.length && !writable) history.value = items[0].id;

      const turn = open?.turns.at(-1);
      if (turn && !turn.is_ceo && lastTurn !== open.id + ':' + turn.index) {
        lastTurn = open.id + ':' + turn.index;
        if (!firstLoad) {
          world()?.speak(turn.employee_id, turn.text, {
            name: turn.name,
            departmentId: turn.department_id,
            turnKey: open.id + ':' + turn.index,
            meeting: true,
          });
        }
      }
      draw();
    } catch (e) {
      status.textContent = e.message;
    }
  }

  async function post(action, payload) {
    const res = await fetch('/api/v1/meetings/' + action, {
      method: 'POST',
      headers: {
        ...headers(),
        'Content-Type': 'application/json',
        'Idempotency-Key': 'desk-meeting-' + crypto.getRandomValues(new Uint32Array(4)).join('-'),
      },
      credentials: 'same-origin',
      body: JSON.stringify({ payload }),
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(body.detail || 'Discussion command failed');
    if (body.result && body.result.error) throw new Error(body.result.error);
    return body.result;
  }

  async function conduct(m, maxTurnsThisRound) {
    running = m.id;
    draw();
    let taken = 0;
    try {
      while (writable && running === m.id) {
        const latestM = items.find((x) => x.id === m.id) || m;
        const empCnt = empTurnCount(latestM);
        if (empCnt >= latestM.limit) break;
        if (maxTurnsThisRound && taken >= maxTurnsThisRound) break;
        const nextSpeaker = latestM.names[empCnt % latestM.names.length] || 'Attendee';
        status.textContent = `Listening to ${nextSpeaker}…`;
        await post('turn', { id: latestM.id, index: latestM.turns.length });
        taken += 1;
        await refresh();
        if (running !== m.id) return;
        const audioSt = window.FSHqAudio ? window.FSHqAudio.getState() : null;
        if (audioSt && !audioSt.muted && audioSt.voiceEnabled) {
          await window.FSHqAudio.waitUntilIdle(9500);
          if (running !== m.id) return;
          await new Promise((resolve) => setTimeout(resolve, 350));
        } else {
          await new Promise((resolve) => setTimeout(resolve, 1200));
        }
      }
      if (running === m.id) {
        status.textContent = 'Round complete. Share your thoughts below, continue, or click Synthesize Plan & Dependencies.';
      }
    } catch (e) {
      status.textContent = e.message;
    } finally {
      if (running === m.id) running = null;
      draw();
    }
  }

  el('form').onsubmit = async (event) => {
    event.preventDefault();
    if (!writable || busy) return;
    const participants = Array.from(selectedAttendees);
    if (!participants.length) {
      status.textContent = 'Select at least 1 employee to invite to the Boardroom.';
      return;
    }
    const topicVal = (el('agenda').value || el('topic').value || '').trim();
    if (!topicVal) {
      status.textContent = 'Enter a brainstorming topic or choose an agenda.';
      return;
    }
    busy = true;
    draw();
    status.textContent = 'Checking attendees and model access…';
    try {
      const payload = {
        project_id: el('project').value || null,
        topic: topicVal,
        participants,
        limit: Number(el('limit').value) || 6,
      };
      if (attachedRepo) {
        payload.repository = { source: attachedRepo.source, key: attachedRepo.key };
      }
      const { id } = await post('start', payload);
      await loadActivity();
      await refresh();
      history.value = id;
      draw();
      const m = selected();
      if (m) {
        status.textContent = 'Team walking to the Conference Room table…';
        running = id;
        draw();
        await new Promise((resolve) => setTimeout(resolve, 2600));
        if (running === id) {
          // Run one collaborative round (each attendee shares initial thoughts), then pause for CEO input!
          await conduct(m, Math.min(m.participants.length, m.limit));
        }
      }
    } catch (e) {
      status.textContent = e.message;
    } finally {
      busy = false;
      draw();
    }
  };

  // Interactive CEO interjection mid-meeting
  const ceoForm = el('ceo-form');
  if (ceoForm) {
    ceoForm.onsubmit = async (ev) => {
      ev.preventDefault();
      const m = selected();
      const inp = el('ceo-input');
      const msg = (inp?.value || '').trim();
      if (!m || !msg || busy || running) return;
      busy = true;
      draw();
      status.textContent = 'Sharing your input with the room…';
      try {
        await post('ceo_message', { id: m.id, message: msg, extend_turns: true });
        if (inp) inp.value = '';
        await refresh();
        const updated = selected();
        busy = false;
        if (updated) {
          await conduct(updated, Math.min(updated.participants.length, 4));
        }
      } catch (e) {
        status.textContent = e.message;
        busy = false;
        draw();
      }
    };
  }

  // Synthesize editable plan & dependencies into sidebar
  el('synthesize-btn')?.addEventListener('click', async () => {
    const m = selected();
    if (!m || busy) return;
    busy = true;
    draw();
    status.textContent = 'Synthesizing project plan, start dependencies & projected budgets…';
    try {
      const res = await post('synthesize', { id: m.id, use_live_model: true });
      editablePlan = res.plan;
      editablePreflight = res.preflight;
      await refresh();
      status.textContent = 'Plan synthesized! Review/edit budgets on the right, then click Approve & Start Project or Send to Pending Decisions.';
    } catch (e) {
      status.textContent = e.message;
    } finally {
      busy = false;
      draw();
    }
  });

  // One-Click Approve Dependencies & Start Project right from Meeting Summary Sidebar
  el('approve-plan-btn')?.addEventListener('click', async () => {
    const m = selected();
    if (!m || !editablePlan || busy) return;
    busy = true;
    draw();
    status.textContent = 'Approving dependencies, staffing seats, allocating budgets & starting workers…';
    try {
      const res = await post('approve_plan', { id: m.id, plan: editablePlan });
      const launch = res.launch || {};
      await refresh();
      await loadActivity();
      if (typeof onReloadAll === 'function') await onReloadAll();
      status.textContent = launch.detail || `Project '${launch.project_id}' started!`;
    } catch (e) {
      status.textContent = e.message;
    } finally {
      busy = false;
      draw();
    }
  });

  // Queue Dependencies & Budgets into CEO Pending Decisions Inbox
  el('queue-decisions-btn')?.addEventListener('click', async () => {
    const m = selected();
    if (!m || !editablePlan || busy) return;
    busy = true;
    draw();
    status.textContent = 'Sending project dependencies & budgets to CEO Pending Decisions Inbox…';
    try {
      const res = await post('queue_decisions', { id: m.id, plan: editablePlan });
      await refresh();
      if (typeof onReloadAll === 'function') await onReloadAll();
      status.textContent = `Queued in CEO Pending Decisions (${res.decision_id}). Approve anytime from Decisions Inbox or here.`;
    } catch (e) {
      status.textContent = e.message;
    } finally {
      busy = false;
      draw();
    }
  });

  // Quick employee presets & filter
  el('attendee-search')?.addEventListener('input', (e) => {
    attendeeFilter = e.target.value || '';
    renderAttendeePicker();
  });
  el('preset-core')?.addEventListener('click', () => {
    userCustomizedAttendees = true;
    selectedAttendees.clear();
    const active = activeRoster();
    ['executive', 'product', 'engineering', 'quality'].forEach((d) => {
      const hit = active.find((e) => String(e.position_id || '').startsWith(d + ':'));
      if (hit) selectedAttendees.add(hit.id);
    });
    renderAttendeePicker();
  });
  el('preset-all')?.addEventListener('click', () => {
    userCustomizedAttendees = true;
    selectedAttendees.clear();
    activeRoster().slice(0, 6).forEach((e) => selectedAttendees.add(e.id));
    renderAttendeePicker();
  });
  el('preset-clear')?.addEventListener('click', () => {
    userCustomizedAttendees = true;
    selectedAttendees.clear();
    renderAttendeePicker();
  });

  // Always allow starting a fresh brainstorming session (closing any stale open meeting cleanly!)
  el('new-btn')?.addEventListener('click', async () => {
    if (!writable || busy) return;
    const open = items.find((m) => m.status === 'open');
    editingLiveAttendees = false;
    if (open) {
      running = null;
      busy = true;
      draw();
      status.textContent = 'Closing previous session to start a new brainstorming meeting…';
      try {
        await post('end', { id: open.id });
        await loadActivity();
        await refresh();
      } catch (e) {
        status.textContent = e.message;
        busy = false;
        draw();
        return;
      }
      busy = false;
    }
    history.value = '';
    status.textContent = 'Pick any 1–6 employees below and enter your brainstorming idea.';
    renderAttendeePicker();
    renderAttachedRepo();
    draw();
  });

  // Toggle live attendee editor during an open meeting
  el('edit-attendees-btn')?.addEventListener('click', () => {
    const m = selected();
    if (!m || m.status !== 'open' || !writable) return;
    editingLiveAttendees = !editingLiveAttendees;
    if (editingLiveAttendees) {
      liveAttendeeDraft = new Set(m.participants || []);
    }
    draw();
  });

  // Browse local drive / private GitHub repo for meeting context
  el('browse-repo-btn')?.addEventListener('click', () => {
    if (window.__repoBrowser) {
      window.__repoBrowser.open({
        initialTab: 'local',
        onSelect: (info) => {
          attachedRepo = info;
          renderAttachedRepo();
        },
      });
    }
  });

  el('resume').onclick = () => {
    const m = selected();
    if (!running && m) conduct(m, Math.min(m.participants.length, 4));
  };
  el('end').onclick = async () => {
    running = null;
    el('end').disabled = true;
    try {
      await post('end', { id: history.value });
      status.textContent = 'Meeting ended. Transcript saved — you can still synthesize or approve the plan from the sidebar.';
      await loadActivity();
      await refresh();
    } catch (e) {
      status.textContent = e.message;
    } finally {
      el('end').disabled = false;
    }
  };
  el('agenda').onchange = () => {
    el('topic').hidden = !!el('agenda').value;
    el('topic').required = !el('topic').hidden;
  };
  history.onchange = () => { status.textContent = ''; draw(); };

  function show(flag) {
    panel.hidden = !flag;
    el('toggle').setAttribute('aria-expanded', String(flag));
    if (flag) {
      world()?.close3DHuds(false);
      refresh();
      renderAttendeePicker();
      renderAttachedRepo();
      const log = el('turns');
      if (log && !log.hidden) {
        requestAnimationFrame(() => { log.scrollTop = log.scrollHeight; });
      }
    }
  }
  el('toggle').onclick = () => show(panel.hidden);
  el('hide').onclick = () => show(false);
  el('focus').onclick = () => world()?.viewTable();
  window.addEventListener('hq-hide-meeting', () => show(false));
  window.addEventListener('hq-meeting', () => {
    loadActivity();
    if (!running) refresh();
  });

  async function invite(item) {
    show(true);
    panel.scrollIntoView({ block: 'center' });
    await refresh();
    if (!writable || items.some((m) => m.status === 'open')) return;
    history.value = '';
    draw();
    el('project').value = item.project_id || '';
    el('agenda').value = '';
    el('agenda').onchange();
    el('topic').value = [item.subject, item.brief, item.acceptance_criteria].filter(Boolean).join(' · ').slice(0, 300);
    const teams = [item.requesting_department_id, item.delivering_department_id].filter(Boolean);
    if (teams.length) {
      selectedAttendees.clear();
      const active = allEmployees.filter((e) => (e.status || 'active') === 'active');
      teams.forEach((tid) => {
        const hit = active.find((e) => String(e.position_id || '').startsWith(tid + ':'));
        if (hit) selectedAttendees.add(hit.id);
      });
      renderAttendeePicker();
    }
    status.textContent = 'Review the attendees and agenda before starting.';
  }

  function setRoster(employees, departments) {
    allEmployees = Array.isArray(employees) ? employees : [];
    allDepartments = Array.isArray(departments) ? departments : [];
    if (window.FSHqAudio && allEmployees.length) {
      window.FSHqAudio.registerEmployees(allEmployees);
    }
    renderAttendeePicker();
  }

  window.addEventListener('hq-watch-meeting', () => show(true));
  return {
    refresh,
    invite,
    setRoster,
    setWrite(flag) { writable = flag; draw(); },
  };
};
