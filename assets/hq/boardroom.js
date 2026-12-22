/* Only the convening client requests turns. Every observer reads committed events. */
window.createBoardroom = function (headers, world, loadActivity) {
  const el = id => document.getElementById('meeting-' + id);
  const history = el('history');
  const panel = el('panel');
  const status = el('status');
  let writable = false, running = null, busy = false, items = [], sequence = 0;
  let lastTurn = '', rendered = '';
  const selected = () => items.find(m => m.id === history.value);

  function draw() {
    const open = items.find(m => m.status === 'open');
    const m = selected();
    el('toggle').textContent = open ? '● Live meeting' : 'Boardroom';
    el('form').hidden = !!m || !writable || !!open;
    el('start').disabled = !writable || busy;
    el('resume').hidden = !writable || !m || m !== open || !!running || m.turns.length >= m.limit;
    el('end').hidden = !writable || !m || m !== open;
    el('summary').textContent = m
      ? m.names.join(' · ') + '  /  ' + m.turns.length + ' of ' + m.limit + ' turns · ' + m.status
      : writable ? '' : 'No recorded discussions yet.';
    const key = m ? [m.id,m.turns.length].join('/') : 'new';
    if (key === rendered) return;
    rendered = key;
    const log = el('turns');
    log.replaceChildren();
    if (!m) return;
    for (const turn of m.turns) {
      const row = document.createElement('article');
      const label = document.createElement('strong');
      label.textContent = turn.name;
      const meta = document.createElement('small');
      meta.textContent = new Date(turn.at).toLocaleTimeString() + ' · ' + turn.profile_id;
      const text = document.createElement('p');
      text.textContent = turn.text;
      row.append(label,meta,text);
      log.append(row);
    }
    if (m === open) log.parentElement.scrollTop = log.parentElement.scrollHeight;
  }

  async function refresh() {
    const seq = ++sequence;
    try {
      const res = await fetch('/api/v1/meetings', {headers:headers()});
      if (!res.ok) throw new Error('Discussion history unavailable.');
      const body = await res.json();
      if (seq !== sequence) return;
      const previous = history.value;
      const firstLoad = !history.options.length;
      const priorOpen = items.find(m => m.status === 'open');
      items = body.items;
      const open = items.find(m => m.status === 'open');
      const choices = items.map(m => new Option(
        (m.status === 'open' ? 'Live' : new Date(m.started_at).toLocaleString()) + ' · ' + m.project_id + ' · ' + m.topic, m.id));
      if (!open) choices.unshift(new Option(writable ? 'New discussion' : 'Select a discussion',''));
      const signature = choices.map(o => o.value + o.text).join('\n');
      if (history.dataset.signature !== signature) {
        history.replaceChildren(...choices);
        history.dataset.signature = signature;
      }
      if (open && priorOpen?.id !== open.id) history.value = open.id;
      else if (items.some(m => m.id === previous)) history.value = previous;
      else if (firstLoad && items.length && !writable) history.value = items[0].id;
      const turn = open?.turns.at(-1);
      if (turn && lastTurn !== open.id + turn.index) {
        lastTurn = open.id + turn.index;
        if (!firstLoad) world()?.speak(turn.employee_id, turn.text);
      }
      draw();
    } catch (e) { status.textContent = e.message; }
  }

  async function post(action, payload) {
    const res = await fetch('/api/v1/meetings/' + action, {
      method:'POST', headers:{...headers(),'Content-Type':'application/json',
        'Idempotency-Key':'desk-meeting-' + crypto.getRandomValues(new Uint32Array(4)).join('-')},
      body:JSON.stringify({payload}),
    });
    const body = await res.json();
    if (!res.ok) throw new Error(body.detail || 'Discussion command failed');
    if (body.result.error) throw new Error(body.result.error);
    return body.result;
  }
  async function conduct(m) {
    running = m.id;
    draw();
    try {
      for (let index = m.turns.length; index < m.limit; index++) {
        if (!writable || running !== m.id) return;
        status.textContent = 'Waiting for ' + m.names[index % m.names.length] + '…';
        await post('turn', {id:m.id,index});
        await refresh();
        if (running !== m.id) return;
        await new Promise(resolve => setTimeout(resolve, 1700));
      }
      if (running === m.id) {
        status.textContent = 'Discussion complete. End the meeting to send everyone back.';
      }
    } catch (e) { status.textContent = e.message; }
    finally { if (running === m.id) running = null; draw(); }
  }
  el('form').onsubmit = async event => {
    event.preventDefault();
    if (!writable || busy) return;
    busy = true;
    draw();
    status.textContent = 'Checking attendees and model access…';
    try {
      const {id} = await post('start', {
        project_id: el('project').value, topic: el('agenda').value || el('topic').value,
        participants: [...el('form').querySelectorAll('.attendee')].map(s => s.value).filter(Boolean),
        limit: Number(el('limit').value)
      });
      await loadActivity();
      await refresh();
      history.value = id;
      draw();
      const m = selected();
      if (m) {
        status.textContent = 'Gathering in the boardroom…';
        running = id;
        draw();
        await new Promise(resolve => setTimeout(resolve, 3600));
        if (running === id) await conduct(m);
      }
    } catch (e) { status.textContent = e.message; }
    finally { busy = false; draw(); }
  };
  el('resume').onclick = () => { if (!running && selected()) conduct(selected()); };
  el('end').onclick = async () => {
    running = null;
    el('end').disabled = true;
    try {
      await post('end', {id:history.value});
      status.textContent = 'Meeting ended. Transcript saved.';
      await loadActivity();
    } catch (e) { status.textContent = e.message; }
    finally { el('end').disabled = false; }
  };
  el('agenda').onchange = () => {
    el('topic').hidden = !!el('agenda').value;
    el('topic').required = !el('topic').hidden;
  };
  history.onchange = () => { status.textContent = ''; draw(); };
  function show(flag) {
    if (flag) { world()?.close3DHuds(false); refresh(); }
    panel.hidden = !flag;
    el('toggle').setAttribute('aria-expanded', String(flag));
  }
  el('toggle').onclick = () => show(panel.hidden);
  el('hide').onclick = () => show(false);
  el('focus').onclick = () => world()?.viewTable();
  window.addEventListener('hq-hide-meeting', () => show(false));
  window.addEventListener('hq-meeting', loadActivity);
  async function invite(item) {
    show(true);
    panel.scrollIntoView({block:'center'});
    await refresh();
    if (!writable || items.some(m => m.status === 'open')) return;
    history.value = '';
    draw();
    el('project').value = item.project_id;
    el('agenda').value = '';
    el('agenda').onchange();
    el('topic').value = [item.subject,item.brief,item.acceptance_criteria].join(' · ').slice(0,300);
    const teams = [item.requesting_department_id,item.delivering_department_id];
    el('form').querySelectorAll('.attendee').forEach((picker,i) => {
      picker.value = [...picker.options].find(o => o.dataset.department === teams[i] && i<2)?.value || '';
    });
    status.textContent = 'Review the attendees and agenda before starting.';
  }
  window.addEventListener('hq-watch-meeting', () => show(true));
  return {refresh, invite, setWrite(flag) { writable = flag; draw(); }};
};
