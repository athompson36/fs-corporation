/* AI Room & Department Architect Chat Agent + Auto-Hire UI for FS-Corporation.
 *
 * Works inside the Graphite & Blue CEO Desk shell (window.FSApp):
 * - Interactive chat agent that fills department context, rules, goals, mission,
 *   head title, room type, and starter positions directly into editable builder fields.
 * - Crafts ideal employees (AI or human) and auto-hires selected candidates to the
 *   appropriate new or existing departments, seats, and HQ rooms in one click.
 */
(function (global) {
  'use strict';

  const DEFAULT_ROOM_TYPES = [
    'workspace', 'engineering-studio', 'design-studio', 'product-lab', 'quality-lab',
    'finance-office', 'operations-center', 'compliance-office', 'marketing-suite',
    'sales-suite', 'media-studio', 'training-center', 'research-library',
    'support-center', 'construction-office', 'boardroom',
  ];

  const ROOM_SIZES = [
    ['1x1', '1 space'],
    ['2x1', '2 wide'],
    ['1x2', '2 deep'],
    ['2x2', '4 spaces'],
    ['3x1', '3 wide'],
    ['4x1', '4 wide'],
  ];

  function linesToList(text) {
    return String(text || '')
      .split(/\r?\n/)
      .map((s) => s.replace(/^\s*[-•*]+\s*/, '').trim())
      .filter(Boolean);
  }

  function listToLines(list) {
    if (!Array.isArray(list)) return String(list || '');
    return list
      .map((item) => {
        if (item && typeof item === 'object') {
          const t = String(item.title || item.goal || '').trim();
          const tgt = String(item.target || '').trim();
          return t ? (tgt ? `${t} (${tgt})` : t) : '';
        }
        return String(item || '').trim();
      })
      .filter(Boolean)
      .join('\n');
  }

  function csvToList(text) {
    return String(text || '')
      .split(/[,\n]+/)
      .map((s) => s.trim())
      .filter(Boolean);
  }

  function slugify(s) {
    return String(s || '')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-|-$/g, '')
      .slice(0, 44);
  }

  function openArchitect(opts) {
    const A = global.FSApp;
    const D = global.FSAppData;
    if (!A || !D) return;
    const { esc, words, cap, plural, usd, btn, pill, fld } = A.ui;
    const options = opts || {};
    const depts = D.depts() || [];
    const roomTypes = [...new Set(DEFAULT_ROOM_TYPES.concat(depts.map((d) => d.room_type).filter(Boolean)))];
    const conn = (A.S.d && A.S.d.conn) || {};
    const aiReady = Boolean(conn.connected);
    const existingDept = options.departmentId ? D.dept(options.departmentId) : null;

    const initialMode = options.mode === 'employees'
      ? 'employees'
      : options.mode === 'room'
      ? 'room'
      : 'department';

    const state = {
      mode: initialMode,
      deptAction: existingDept ? 'update' : (initialMode === 'employees' ? 'none' : 'create'),
      floorplanId: options.floorplanId || null,
      gridX: options.gridX != null ? Number(options.gridX) : null,
      gridY: options.gridY != null ? Number(options.gridY) : null,
      placeRoom: options.placeRoom !== undefined ? Boolean(options.placeRoom) : (initialMode !== 'employees'),
      messages: [],
      employees: [],
      sending: false,
      applying: false,
      lastUsage: null,
      draft: {
        id: (options.draft && options.draft.id) || (existingDept ? existingDept.id : ''),
        name: (options.draft && options.draft.name) || (existingDept ? existingDept.name : ''),
        head_title: (options.draft && options.draft.head_title) || (existingDept ? existingDept.head_title : ''),
        mission: (options.draft && options.draft.mission) || (existingDept ? existingDept.mission : ''),
        room_type: (options.draft && options.draft.room_type) || (existingDept ? existingDept.room_type : 'workspace'),
        context: (options.draft && options.draft.context) || (existingDept ? (existingDept.context || '') : ''),
        rules: (options.draft && options.draft.rules) || (existingDept ? (existingDept.rules || []) : []),
        goals: (options.draft && options.draft.goals) || (existingDept ? (existingDept.goals || []) : []),
        starter_positions: (options.draft && options.draft.starter_positions) || (existingDept ? (existingDept.positions || []).map((p) => p.title) : []),
        room_label: (options.draft && options.draft.room_label) || (existingDept ? existingDept.name : ''),
        room_size: (options.draft && options.draft.room_size) || '1x1',
        room_capacity: (options.draft && options.draft.room_capacity) || 3,
      },
    };

    const heading = initialMode === 'employees'
      ? 'AI Hiring Architect — Create Ideal Employees & Auto-Hire'
      : existingDept
      ? `AI Room & Department Architect — ${existingDept.name}`
      : initialMode === 'room'
      ? 'AI Room & Department Architect'
      : 'AI Department & Team Architect';

    const subtitle = state.floorplanId != null && state.gridX != null
      ? `Building on floorplan cell (${state.gridX + 1}, ${state.gridY + 1}). Chat to draft rules, context, goals, and auto-hire ideal staff.`
      : 'Chat with the AI architect to fill out department context, rules, and goals, create ideal employees, and auto-hire them to the appropriate departments.';

    const quickPrompts = initialMode === 'employees'
      ? [
          ['Suggest 3 ideal hires', 'Create 3 ideal employees matched to the most appropriate departments in our company with clear roles, skills, and traits ready to auto-hire.'],
          ['Staff Design & UX', 'Create 2 ideal user experience and design specialists for Art and Design who complement the team.'],
          ['Staff Engineering', 'Create 2 ideal senior software and systems engineers for Engineering ready to ship production work.'],
        ]
      : existingDept
      ? [
          ['Fill rules, context & goals', `Write detailed operational context, 6 crisp rules, and 5 measurable goals for the ${existingDept.name} department.`],
          ['Create 2 ideal hires', `Keep the ${existingDept.name} department aligned and create 2 ideal employees tailored to ${existingDept.name} ready to auto-hire.`],
          ['Full refresh + ideal team', `Refresh ${existingDept.name}'s context, rules, and goals, and propose 3 ideal employees to hire into ${existingDept.name}.`],
        ]
      : [
          ['Fill rules, context & goals', 'Fill out comprehensive department context, 6 practical operational rules, 5 measurable goals, mission, and starter roles for the department I am building.'],
          ['Design department + 3 ideal hires', 'Design a complete new department with rules, context, goals, and 3 ideal employees (including a department head) ready to auto-hire.'],
          ['R&D Prototyping Lab', 'Design an AI Prototyping & Innovation Lab department with clear safety/quality rules, context, quarterly goals, and 3 ideal employees ready to auto-hire.'],
        ];

    const deptActionOpts = [
      ['create', 'Create a new department'],
      ['update', 'Update an existing department'],
      ['none', 'Auto-hire employees into existing departments only'],
    ];

    const html = `
      <div class="fl sb">
        <div>
          <h3 id="fs-dlg-t">${esc(heading)}</h3>
          <p class="m s">${esc(subtitle)}</p>
        </div>
        ${btn('', { i: 'x', act: 'close', c: 'sq pl', aria: 'Close' })}
      </div>
      <div class="arch-layout">
        <div class="arch-chat-col">
          <div class="fl sb">
            <b>Architect Chat Agent</b>
            ${aiReady ? pill('AI Ready', 'a') : pill('Connect AI in Settings', 'w')}
          </div>
          <div class="fl wrap arch-chips" id="arch-quick-chips">
            ${quickPrompts.map(([label, prompt]) => `<button type="button" class="tog arch-chip" data-arch-prompt="${esc(prompt)}">${esc(label)}</button>`).join('')}
          </div>
          <div class="arch-log" id="arch-log" aria-live="polite">
            <div class="msg">Tell me what kind of room, department, or ideal team you want. I will draft the department's <b>context</b>, <b>rules</b>, and <b>goals</b> directly into the form and prepare ideal employees you can auto-hire with one click.</div>
          </div>
          <div class="arch-input-box">
            <textarea id="arch-chat-input" rows="3" placeholder="e.g. Build a Spatial Audio Lab with strict latency rules, calibration context, Q2 delivery goals, and 3 ideal hires…" ${aiReady ? '' : 'disabled'}></textarea>
            <div class="fl sb arch-input-bar">
              <label class="fl s m" style="gap:6px">
                <span>Ideal hires</span>
                <select id="arch-emp-count" style="height:34px;border-radius:10px;background:var(--bg);border:1px solid var(--line);padding:0 10px">
                  <option value="0">0 (Dept only)</option>
                  <option value="1">1</option>
                  <option value="2">2</option>
                  <option value="3" selected>3</option>
                  <option value="4">4</option>
                  <option value="5">5</option>
                </select>
              </label>
              <button type="button" class="b pri" id="arch-send-btn" ${aiReady ? '' : 'disabled'}>Ask Architect</button>
            </div>
            ${aiReady ? '' : '<p class="m s">Connect an AI provider in <b>Settings → AI Models</b> (or API Manager) to enable the Architect Chat Agent. You can still fill the form manually on the right.</p>'}
            <p class="err" id="arch-chat-err" role="alert"></p>
          </div>
        </div>

        <div class="arch-form-col">
          <form id="arch-apply-form" class="col">
            <div class="g half">
              ${fld('Action', 'dept_action', { opts: deptActionOpts, v: state.deptAction })}
              <div id="arch-existing-dept-wrap" ${state.deptAction === 'update' ? '' : 'hidden'}>
                ${fld('Existing department', 'existing_department_id', { opts: depts.map((d) => [d.id, d.name]), v: existingDept ? existingDept.id : (depts[0] ? depts[0].id : '') })}
              </div>
            </div>

            <div id="arch-dept-fields" class="col" ${state.deptAction === 'none' ? 'hidden' : ''}>
              <div class="g half">
                ${fld('Department name', 'name', { v: state.draft.name, ph: 'e.g. Spatial Audio Lab' })}
                ${fld('Department head title', 'head_title', { v: state.draft.head_title, ph: 'e.g. Director of Spatial Audio' })}
              </div>
              <div class="g half">
                ${fld('Kind of room', 'room_type', { opts: roomTypes.map((t) => [t, words(t)]), v: state.draft.room_type })}
                ${fld('Starter jobs (comma-separated)', 'starter_positions', { v: (state.draft.starter_positions || []).join(', '), ph: 'Lead Engineer, QA Specialist' })}
              </div>
              ${fld('Mission', 'mission', { lines: 2, v: state.draft.mission, ph: 'What this department owns and delivers' })}
              ${fld('Department context', 'context', { lines: 3, v: state.draft.context, ph: 'Operational scope, workflows, handoffs, inputs/outputs… (ask the chat agent to fill this)' })}
              <div class="g half">
                ${fld('Department rules (one per line)', 'rules', { lines: 4, v: listToLines(state.draft.rules), ph: 'One operational rule per line…' })}
                ${fld('Department goals (one per line)', 'goals', { lines: 4, v: listToLines(state.draft.goals), ph: 'One measurable goal per line…' })}
              </div>
              <div class="arch-room-bar">
                <label class="fl" style="gap:8px;cursor:pointer">
                  <input type="checkbox" name="place_room" id="arch-place-room" ${state.placeRoom ? 'checked' : ''}/>
                  <b>${state.floorplanId && state.gridX != null ? `Place room at space (${state.gridX + 1}, ${state.gridY + 1})` : 'Auto-place room on 3D HQ floorplan'}</b>
                </label>
                <div class="g half" style="margin-top:10px">
                  ${fld('Room size', 'room_size', { opts: ROOM_SIZES, v: state.draft.room_size })}
                  ${fld('Seats', 'room_capacity', { type: 'number', min: 1, v: state.draft.room_capacity })}
                </div>
              </div>
            </div>

            <div class="arch-emps-section">
              <div class="fl sb">
                <b>Ideal employees to auto-hire (<span id="arch-emp-selected-count">0</span>)</b>
                <button type="button" class="lk" id="arch-add-manual-emp">+ Add employee row</button>
              </div>
              <div id="arch-emps-list" class="col" style="margin-top:8px">
                <p class="m s">Chat with the Architect to generate ideal employees, or click "+ Add employee row" to add one manually (AI or Human).</p>
              </div>
            </div>

            <p class="err" id="arch-apply-err" role="alert"></p>
            <div class="fl end wrap">
              ${btn('Cancel', { act: 'close' })}
              <button type="submit" class="b pri" id="arch-apply-btn">Save &amp; apply</button>
            </div>
          </form>
        </div>
      </div>
    `;

    A.dialog(html, {
      wide: true,
      after: (dlgEl) => {
        dlgEl.classList.add('arch-dlg');
        const form = dlgEl.querySelector('#arch-apply-form');
        const logEl = dlgEl.querySelector('#arch-log');
        const inputEl = dlgEl.querySelector('#arch-chat-input');
        const sendBtn = dlgEl.querySelector('#arch-send-btn');
        const countSel = dlgEl.querySelector('#arch-emp-count');
        const chatErr = dlgEl.querySelector('#arch-chat-err');
        const applyErr = dlgEl.querySelector('#arch-apply-err');
        const applyBtn = dlgEl.querySelector('#arch-apply-btn');
        const empsListEl = dlgEl.querySelector('#arch-emps-list');
        const empCountEl = dlgEl.querySelector('#arch-emp-selected-count');
        const deptFieldsWrap = dlgEl.querySelector('#arch-dept-fields');
        const existingWrap = dlgEl.querySelector('#arch-existing-dept-wrap');
        const actionSel = form.querySelector('[name=dept_action]');
        const existingDeptSel = form.querySelector('[name=existing_department_id]');

        function readFormDraft() {
          const action = actionSel.value;
          const existingId = existingDeptSel ? existingDeptSel.value : '';
          const name = (form.querySelector('[name=name]').value || '').trim();
          return {
            id: action === 'update' ? existingId : (state.draft.id || slugify(name)),
            name,
            head_title: (form.querySelector('[name=head_title]').value || '').trim(),
            room_type: form.querySelector('[name=room_type]').value || 'workspace',
            mission: (form.querySelector('[name=mission]').value || '').trim(),
            context: (form.querySelector('[name=context]').value || '').trim(),
            rules: linesToList(form.querySelector('[name=rules]').value),
            goals: linesToList(form.querySelector('[name=goals]').value),
            starter_positions: csvToList(form.querySelector('[name=starter_positions]').value),
            room_size: form.querySelector('[name=room_size]').value || '1x1',
            room_capacity: Number(form.querySelector('[name=room_capacity]').value || 3),
            room_label: name || state.draft.room_label || '',
          };
        }

        function writeFormDraft(draft) {
          if (!draft) return;
          state.draft = Object.assign({}, state.draft, draft);
          if (draft.name) form.querySelector('[name=name]').value = draft.name;
          if (draft.head_title) form.querySelector('[name=head_title]').value = draft.head_title;
          if (draft.room_type && [...form.querySelector('[name=room_type]').options].some((o) => o.value === draft.room_type)) {
            form.querySelector('[name=room_type]').value = draft.room_type;
          }
          if (draft.mission) form.querySelector('[name=mission]').value = draft.mission;
          if (draft.context !== undefined) form.querySelector('[name=context]').value = draft.context || '';
          if (draft.rules !== undefined) form.querySelector('[name=rules]').value = listToLines(draft.rules);
          if (draft.goals !== undefined) form.querySelector('[name=goals]').value = listToLines(draft.goals);
          if (draft.starter_positions !== undefined) {
            form.querySelector('[name=starter_positions]').value = Array.isArray(draft.starter_positions)
              ? draft.starter_positions.join(', ')
              : String(draft.starter_positions || '');
          }
          if (draft.room_size && [...form.querySelector('[name=room_size]').options].some((o) => o.value === draft.room_size)) {
            form.querySelector('[name=room_size]').value = draft.room_size;
          }
          if (draft.room_capacity) form.querySelector('[name=room_capacity]').value = String(draft.room_capacity);
          // Pulse highlight on context/rules/goals so the user sees what the AI filled
          ['context', 'rules', 'goals'].forEach((fname) => {
            const fieldEl = form.querySelector(`[name=${fname}]`);
            if (fieldEl && fieldEl.value.trim()) {
              fieldEl.classList.add('arch-filled');
              setTimeout(() => fieldEl.classList.remove('arch-filled'), 1600);
            }
          });
        }

        function updateApplyLabel() {
          const selectedCount = state.employees.filter((e) => e._selected !== false).length;
          empCountEl.textContent = String(selectedCount);
          const action = actionSel.value;
          const place = Boolean(form.querySelector('#arch-place-room').checked);
          if (action === 'none') {
            applyBtn.textContent = selectedCount ? `Auto-hire ${plural(selectedCount, 'person', 'people')}` : 'Add an employee first';
            applyBtn.disabled = state.applying || selectedCount === 0;
            return;
          }
          applyBtn.disabled = state.applying;
          const verb = action === 'create' ? (place ? 'Create department, room' : 'Create department') : (place ? 'Update department & room' : 'Update department');
          applyBtn.textContent = selectedCount ? `${verb} & auto-hire ${selectedCount}` : verb;
        }

        function allTargetDeptOptions() {
          const curDraft = readFormDraft();
          const opts = [];
          if (actionSel.value === 'create' && curDraft.name) {
            const did = curDraft.id || slugify(curDraft.name);
            if (did && !depts.some((d) => d.id === did)) {
              opts.push([did, `${curDraft.name} (new)`]);
            }
          }
          depts.forEach((d) => opts.push([d.id, d.name]));
          return opts;
        }

        function renderEmployees() {
          if (!state.employees.length) {
            empsListEl.innerHTML = '<p class="m s">Chat with the Architect to generate ideal employees, or click "+ Add employee row" to add one manually (AI or Human).</p>';
            updateApplyLabel();
            return;
          }
          const targetOpts = allTargetDeptOptions();
          empsListEl.innerHTML = state.employees.map((emp, idx) => {
            const checked = emp._selected !== false;
            const deptChoices = targetOpts.some(([id]) => id === emp.department_id)
              ? targetOpts
              : (emp.department_id ? [[emp.department_id, emp.department_id]].concat(targetOpts) : targetOpts);
            return `
              <div class="arch-emp-card" data-emp-idx="${idx}">
                <div class="fl sb">
                  <label class="fl" style="gap:8px;cursor:pointer;min-width:0;flex:1">
                    <input type="checkbox" data-emp-field="_selected" ${checked ? 'checked' : ''}/>
                    <input type="text" data-emp-field="display_name" value="${esc(emp.display_name || '')}" placeholder="Full name" style="height:34px;border-radius:9px;background:var(--bg);border:1px solid var(--line);padding:0 10px;font-weight:600;min-width:120px;flex:1"/>
                  </label>
                  <select data-emp-field="employee_type" style="height:34px;border-radius:9px;background:var(--bg);border:1px solid var(--line);padding:0 10px;width:96px">
                    <option value="ai" ${emp.employee_type !== 'human' ? 'selected' : ''}>AI</option>
                    <option value="human" ${emp.employee_type === 'human' ? 'selected' : ''}>Human</option>
                  </select>
                  <button type="button" class="lk" data-emp-remove="${idx}" aria-label="Remove">Remove</button>
                </div>
                <div class="g half" style="margin-top:8px">
                  <input type="text" data-emp-field="title" value="${esc(emp.title || '')}" placeholder="Role title" style="height:34px;border-radius:9px;background:var(--bg);border:1px solid var(--line);padding:0 10px"/>
                  <select data-emp-field="department_id" style="height:34px;border-radius:9px;background:var(--bg);border:1px solid var(--line);padding:0 10px">
                    ${deptChoices.map(([did, dname]) => `<option value="${esc(did)}" ${did === emp.department_id ? 'selected' : ''}>${esc(dname)}</option>`).join('')}
                  </select>
                </div>
                <div class="fl sb wrap" style="margin-top:8px;gap:8px">
                  <label class="fl s m" style="gap:6px;cursor:pointer">
                    <input type="checkbox" data-emp-field="assign_as_head" ${emp.assign_as_head ? 'checked' : ''}/>
                    <span>Appoint as department head</span>
                  </label>
                  <div class="fl wrap" style="gap:4px">
                    ${(emp.personality_traits || []).slice(0, 3).map((t) => pill(cap(t))).join('')}
                    ${(emp.skills || []).slice(0, 2).map((s) => pill(s, 'a')).join('')}
                  </div>
                </div>
                ${emp.background ? `<p class="m s" style="margin-top:6px">${esc(emp.background)}</p>` : ''}
              </div>
            `;
          }).join('');
          updateApplyLabel();
        }

        function appendMsg(role, text, meta) {
          const metaHtml = meta ? `<div class="m s" style="margin-top:4px">${esc(meta)}</div>` : '';
          logEl.insertAdjacentHTML('beforeend', `<div class="msg ${role === 'user' ? 'me' : ''}">${esc(text)}${metaHtml}</div>`);
          logEl.scrollTop = logEl.scrollHeight;
        }

        function syncDeptModeUi() {
          const act = actionSel.value;
          existingWrap.hidden = act !== 'update';
          deptFieldsWrap.hidden = act === 'none';
          if (act === 'update' && existingDeptSel && existingDeptSel.value) {
            const d = D.dept(existingDeptSel.value);
            if (d) {
              writeFormDraft({
                id: d.id,
                name: d.name,
                head_title: d.head_title,
                mission: d.mission,
                room_type: d.room_type,
                context: d.context || '',
                rules: d.rules || [],
                goals: d.goals || [],
                starter_positions: (d.positions || []).map((p) => p.title),
              });
            }
          }
          renderEmployees();
        }

        actionSel.addEventListener('change', syncDeptModeUi);
        if (existingDeptSel) existingDeptSel.addEventListener('change', syncDeptModeUi);
        form.querySelector('#arch-place-room').addEventListener('change', updateApplyLabel);

        empsListEl.addEventListener('input', (ev) => {
          const card = ev.target.closest('[data-emp-idx]');
          if (!card) return;
          const idx = Number(card.dataset.empIdx);
          const field = ev.target.dataset.empField;
          if (!field || !state.employees[idx]) return;
          state.employees[idx][field] = ev.target.type === 'checkbox' ? ev.target.checked : ev.target.value;
          updateApplyLabel();
        });
        empsListEl.addEventListener('change', (ev) => {
          const card = ev.target.closest('[data-emp-idx]');
          if (!card) return;
          const idx = Number(card.dataset.empIdx);
          const field = ev.target.dataset.empField;
          if (!field || !state.employees[idx]) return;
          state.employees[idx][field] = ev.target.type === 'checkbox' ? ev.target.checked : ev.target.value;
          if (field === 'employee_type') {
            state.employees[idx].is_human = ev.target.value === 'human';
          }
          updateApplyLabel();
        });
        empsListEl.addEventListener('click', (ev) => {
          const rem = ev.target.closest('[data-emp-remove]');
          if (!rem) return;
          state.employees.splice(Number(rem.dataset.empRemove), 1);
          renderEmployees();
        });

        dlgEl.querySelector('#arch-add-manual-emp').addEventListener('click', () => {
          const curDraft = readFormDraft();
          const defaultDept = (actionSel.value !== 'none' && (curDraft.id || slugify(curDraft.name))) || (depts[0] ? depts[0].id : 'executive');
          state.employees.push({
            _selected: true,
            display_name: '',
            title: curDraft.head_title || 'Specialist',
            department_id: defaultDept,
            assign_as_head: state.employees.length === 0 && actionSel.value === 'create',
            employee_type: 'ai',
            is_human: false,
            seniority: 'senior',
            background: '',
            personality_traits: [],
            skills: [],
          });
          renderEmployees();
        });

        async function sendChat(promptText) {
          const text = String(promptText || inputEl.value || '').trim();
          if (!text || state.sending) return;
          chatErr.textContent = '';
          state.sending = true;
          sendBtn.disabled = true;
          sendBtn.textContent = 'Thinking…';
          inputEl.value = '';
          state.messages.push({ role: 'user', content: text });
          appendMsg('user', text);

          try {
            const curDraft = readFormDraft();
            const reqMode = actionSel.value === 'none'
              ? 'employees'
              : (Number(countSel.value) > 0 ? 'full' : 'department');
            const res = await A.send('POST', 'org/architect/chat', {
              messages: state.messages,
              current_draft: curDraft,
              mode: reqMode,
              desired_employee_count: Number(countSel.value || 0),
            });
            const reply = res.reply || 'Draft updated.';
            state.messages.push({ role: 'assistant', content: reply });
            const meta = [
              res.profile_id ? A.aiName(res.profile_id) : (res.model_used || ''),
              res.cost_cents ? usd(res.cost_cents) : '',
            ].filter(Boolean).join(' · ');
            appendMsg('assistant', reply, meta);

            if (res.department_draft && actionSel.value !== 'none') {
              writeFormDraft(res.department_draft);
            }
            if (Array.isArray(res.ideal_employees) && res.ideal_employees.length) {
              state.employees = res.ideal_employees.map((e) => Object.assign({ _selected: true }, e));
              renderEmployees();
            } else {
              updateApplyLabel();
            }
          } catch (err) {
            chatErr.textContent = err.message || 'Architect chat failed.';
            state.messages.pop();
          } finally {
            state.sending = false;
            sendBtn.disabled = !aiReady;
            sendBtn.textContent = 'Ask Architect';
          }
        }

        sendBtn.addEventListener('click', () => sendChat());
        inputEl.addEventListener('keydown', (ev) => {
          if (ev.key === 'Enter' && !ev.shiftKey) {
            ev.preventDefault();
            sendChat();
          }
        });
        dlgEl.querySelector('#arch-quick-chips').addEventListener('click', (ev) => {
          const chip = ev.target.closest('[data-arch-prompt]');
          if (!chip || !aiReady) return;
          sendChat(chip.dataset.archPrompt);
        });

        form.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          applyErr.textContent = '';
          const action = actionSel.value;
          const draft = readFormDraft();
          const selectedEmps = state.employees.filter((e) => e._selected !== false && String(e.display_name || '').trim());

          if (action !== 'none' && !draft.name) {
            applyErr.textContent = 'Give the department a name (or ask the Architect chat to draft one).';
            return;
          }
          if (action === 'none' && !selectedEmps.length) {
            applyErr.textContent = 'Ask the Architect to generate ideal employees or add one manually.';
            return;
          }

          state.applying = true;
          applyBtn.disabled = true;
          applyBtn.textContent = 'Applying…';
          try {
            const place = Boolean(form.querySelector('#arch-place-room').checked);
            const payload = {
              department_action: action,
              department_draft: action === 'none' ? null : draft,
              place_room: action !== 'none' && place,
              employees: selectedEmps.map((e) => {
                const copy = Object.assign({}, e);
                delete copy._selected;
                return copy;
              }),
              auto_hire: selectedEmps.length > 0,
            };
            if (action !== 'none' && place && state.floorplanId && state.gridX != null && state.gridY != null) {
              payload.room_spec = {
                floorplan_id: state.floorplanId,
                grid_x: state.gridX,
                grid_y: state.gridY,
                size: draft.room_size || '1x1',
                capacity: Number(draft.room_capacity || 3),
                room_type: draft.room_type || 'workspace',
                label: draft.room_label || draft.name,
                status: 'active',
              };
            }
            const res = await A.send('POST', 'org/architect/apply', payload);
            A.closeDialog();
            const pieces = [];
            if (res.department) {
              pieces.push(res.department_created ? `${res.department.name} created` : `${res.department.name} updated`);
            }
            if (res.room) pieces.push('room placed');
            if (res.hired_count) pieces.push(`auto-hired ${plural(res.hired_count, 'person', 'people')}`);
            await A.changed((pieces.join(', ') || 'Changes applied') + '.');
            if (typeof options.onApplied === 'function') options.onApplied(res);
          } catch (err) {
            applyErr.textContent = err.message || 'Could not apply changes.';
          } finally {
            state.applying = false;
            updateApplyLabel();
          }
        });

        renderEmployees();
      },
    });
  }

  global.FSOrgArchitect = { open: openArchitect };
})(window);
