/* Owner-only Desk tools. No repository contents in browser storage. */
window.createRepositoryWork = function (headers, reload) {
  const el = key => document.getElementById('rw-' + key);
  const api = '/api/v1/repository-work';
  let data, item, linked, projects = [], departments = [], loading = false;
  let pending, selectedFile;
  const show = (id, visible) => { el(id).hidden = !visible; };
  function message(text, error = false) {
    el('status').textContent = text;
    el('status').dataset.error = error ? '1' : '0';
  }
  async function run(fn) {
    if (loading) return;
    loading = el('controls').disabled = el('refresh').disabled = true;
    message('Working…');
    try { await fn(); }
    catch (err) { message(err.message, true); }
    finally { loading = el('controls').disabled = el('refresh').disabled = false; }
  }
  async function request(route, options = {}) {
    const res = await fetch(api + route, {cache: 'no-store', headers: headers(), ...options});
    const body = await res.json();
    if (!res.ok) throw Error(body.detail || body.error || 'Repository request failed');
    return body;
  }
  function options(id, rows, placeholder, value) {
    const field = el(id);
    const current = value ?? field.value;
    const entries = rows.map(r => new Option(r.name || r.id, r.id));
    if (placeholder) entries.unshift(new Option(placeholder, ''));
    field.replaceChildren(...entries);
    if (entries.some(e => e.value === current)) field.value = current;
  }
  function activate() {
    const dep = departments.find(d => d.id === el('department').value);
    show('activation', dep && !dep.initially_active);
  }
  function populate(p, d) {
    projects = p;
    departments = d;
    options('project', projects.map(r => ({id:r.id})), 'New project · automatic ID');
    options('department', departments.filter(r => r.seat?.status === 'active' && r.seat.principal_id),
      'Select a staffed department');
    activate();
  }
  function presets(key, rows, defaultText) {
    const field = el(key + '-preset');
    options(key + '-preset', [{id:defaultText, name:'Suggested for this assignment'},
      ...rows.map(r => ({id:r.body, name:r.label}))], 'Custom');
    field.onchange = () => { el(key).value = field.value; };
    el(key).oninput = () => { field.value = ''; };
    field.value = el(key).value = defaultText;
  }
  function defaults() {
    const plan = el('mode').value === 'proposal';
    presets('brief', data.briefs, plan ? 'Propose the next deliverable and a practical implementation plan.' :
      'Complete the scoped project work and document how to verify it.');
    presets('criteria', data.criteria, plan ? 'Identify scope, risks, dependencies and measurable acceptance tests.' :
      'Deliver the requested changes with reproducible verification steps and an independent review.');
  }
  async function sources(choice) {
    const src = el('source').value;
    options('key', [], 'Loading…');
    if (src === 'local') {
      el('source-note').textContent = 'Server folder · ' + data.root;
      const rows = (data.local || []).map(id => ({id}));
      options('key', rows, rows.length ? 'Choose a repository' : 'No repositories found', choice || '');
    } else if (src === 'local_path') {
      el('source-note').textContent = data.local_drive_allowed
        ? 'Owner-selected folders anywhere on your local drive (Git or non-Git) — click Browse Local Drive / GitHub below.'
        : 'Click Browse Local Drive / GitHub below to choose & attach a local folder directly from your computer.';
      const rows = (data.registered_local || []).map(r => ({id: r.path, name: `${r.name} (${r.path})`}));
      if (choice && !rows.some(r => r.id === choice)) {
        rows.unshift({id: choice, name: choice});
      }
      options('key', rows, rows.length ? 'Choose a local folder' : 'Click Browse Local Drive to add a folder', choice || '');
    } else if (src === 'github_pat') {
      el('source-note').textContent = 'Private & public GitHub repositories via GITHUB_TOKEN or public URL — click Browse Local Drive / GitHub below.';
      let rows = [];
      try {
        rows = (await request('?github_pat=true')).repositories || [];
      } catch (e) {
        rows = [];
      }
      if (choice && !rows.some(r => r.id === choice)) {
        rows.unshift({id: choice, name: choice});
      }
      options('key', rows, rows.length ? 'Choose a GitHub repository' : 'Click Browse Local Drive / GitHub to connect PAT or enter repo URL', choice || '');
    } else {
      el('source-note').textContent = 'Only repositories accessible to the installed GitHub App are listed.';
      const rows = (await request('?github=true')).repositories;
      options('key', rows, rows.length ? 'Choose a repository' : 'No repositories found', choice || '');
    }
    message('');
  }
  function unlink() {
    linked = null;
    show('linked', false);
    for (const key of ['source', 'key', 'mode', 'project']) el(key).disabled = false;
  }
  async function reset() {
    unlink();
    el('form').reset();
    activate();
    defaults();
    await sources();
  }
  async function implement() {
    await reset();
    el('source').value = item.source;
    await sources(item.key);
    if (!projects.some(r => r.id === item.project_id)) await reload();
    el('project').value = item.project_id;
    el('department').value = '';
    el('mode').value = 'completion';
    if (!el('key').value || !el('project').value) throw Error('Refresh available repositories and projects.');
    linked = item.id;
    for (const key of ['source', 'key', 'mode', 'project']) el(key).disabled = true;
    defaults();
    el('brief').value = 'Implement the approved proposal for ' + item.name + ' and document the verification steps.';
    el('brief-preset').value = '';
    el('linked').textContent = 'Using approved proposal ' + item.head.slice(0, 12) + ' in a fresh review repository.';
    show('linked', true);
    el('new').open = true;
    el('new').scrollIntoView();
    message('');
  }
  async function file() {
    const name = el('file').value;
    const proposal = item.mode === 'proposal';
    show('new-file', !proposal && !name);
    el('content').value = el('path').value = '';
    selectedFile = null;
    const read = proposal ? item.last_file : name;
    if (read) {
      const result = await request('?' + new URLSearchParams({rid:item.id, name:read}));
      if (result.head !== item.head) throw Error('Stale revision. Refresh before editing.');
      el('content').value = result.content;
    }
    selectedFile = name;
    message('');
  }
  async function open(id) {
    show('detail', false);
    if (!id) { message(''); return; }
    const detail = await request('?rid=' + encodeURIComponent(id));
    item = detail.item;
    const {mode, status, head} = item;
    const closed = ['merged', 'closed', 'PR opened'].includes(status);
    el('title').textContent = item.name + ' · ' + item.department + ' · ' + mode;
    const usd = cents => '$' + (cents / 100).toFixed(2);
    el('meta').textContent = [item.project_id + ' · ' + item.lead + ' · ' + usd(item.spent) + ' of ' + usd(item.budget),
      'Private repository · ' + detail.repository, 'Base · ' + item.base, 'Revision · ' + head].join('\n');
    el('summary').textContent = item.brief + '\nAcceptance · ' + item.criteria;
    el('phase').textContent = status;
    const diff = document.createDocumentFragment();
    for (const line of (detail.diff || 'No changes saved yet.').split('\n')) {
      const span = document.createElement('span');
      span.className = line.startsWith('+') ? 'added' : line.startsWith('-') ? 'removed' : '';
      span.textContent = line + '\n';
      diff.appendChild(span);
    }
    el('diff').replaceChildren(diff);
    el('findings').textContent = item.findings ? item.reviewer + ' · ' + item.findings : '';
    show('inspect', !!detail.diff && !closed && status !== 'approved');
    show('approve', status === 'inspected');
    show('implement', status === 'approved' && mode === 'proposal');
    show('merge', status === 'approved');
    show('pr', status === 'approved' && item.source === 'github');
    show('link', !!item.pr);
    if (item.pr) el('link').href = item.pr;
    show('close', !closed);
    show('edit', !closed);
    el('edit').open = !detail.diff;
    el('manual').open = false;
    el('instructions').value = mode === 'proposal' ? 'Prepare the proposal as Markdown.' : 'Implement the brief in this file.';
    el('file-label').textContent = mode === 'proposal' ? 'Optional context for the proposal' : 'File to update';
    options('file', detail.files.map(id => ({id})), mode === 'proposal' ? 'Brief only' : 'Create a file',
      mode === 'completion' ? item.last_file || '' : '');
    show('detail', true);
    if (!closed) await file();
    message('');
  }
  async function refresh(id) {
    const initial = !data;
    data = await request('');
    show('controls', true);
    if (initial) await reset();
    else if (el('source').value === 'local' && !linked) await sources(el('key').value);
    options('items', data.items.map(r => ({id:r.id,
      name:[r.name, r.department, r.mode, r.status, r.id.slice(0,6)].join(' · ')})),
      data.items.length ? 'Select an assignment' : 'No assignments yet', id || el('items').value || data.items[0]?.id);
    el('new').open = !data.items.length;
    await open(el('items').value);
  }
  async function post(action, values) {
    const payload = action === 'assign' ? values : {id:item.id, head:item.head, revision:item.revision, ...values};
    const body = JSON.stringify({payload});
    if (!pending || pending.body !== body || pending.action !== action)
      pending = {action, body, key:crypto.randomUUID()};
    const response = await request('/' + action, {method:'POST', body, headers:{
      ...headers(), 'Content-Type':'application/json', 'Idempotency-Key':pending.key}});
    pending = null;
    if (action === 'assign') await reset();
    await refresh(response.result.id);
    if (['assign','merge','pr','close'].includes(action)) await reload();
    if (response.result.error) message(response.result.error, true);
    else message(({assign:'Assigned to department.', save:'Private revision saved.', draft:'Private draft saved.',
      approve:'Approved. Main is unchanged.', pr:'Pull request opened on GitHub.', merge:'Verified main at ' + item.head.slice(0,12),
      close:'Closed without delivery.', inspect:'Quality review recorded.'})[action]);
  }
  el('form').onsubmit = e => {
    e.preventDefault();
    const values = Object.fromEntries(['source','key','mode','project','department','brief','criteria'].map(k => [k,el(k).value]));
    run(() => post('assign', {...values, budget:Number(el('budget').value),
      activate:el('activate').checked, proposal:linked}));
  };
  el('reset').onclick = () => run(reset);
  el('refresh').onclick = () => run(() => refresh());
  el('source').onchange = () => run(() => sources());
  const openRepoBrowserHandler = () => {
    if (!window.__repoBrowser) return;
    const srcVal = el('source').value;
    window.__repoBrowser.open({
      initialTab: srcVal === 'github_pat' ? 'github' : 'local',
      onSelect: async (info) => {
        await run(async () => {
          data = await request('');
          show('controls', true);
          if (!el('brief').value.trim() || !el('criteria').value.trim()) defaults();
          const targetSource = info.source === 'github_pat' ? 'github_pat' : 'local_path';
          const targetKey = info.key || info.path || info.full_name || '';
          el('source').value = targetSource;
          await sources(targetKey);
          if (!el('department').value) {
            const firstStaffed =
              departments.find(r => r.seat?.status === 'active' && r.seat.principal_id && r.initially_active)
              || departments.find(r => r.seat?.status === 'active' && r.seat.principal_id);
            if (firstStaffed) {
              el('department').value = firstStaffed.id;
              activate();
              if (!firstStaffed.initially_active) el('activate').checked = true;
            }
          }
          el('new').open = true;
          message(`Selected ${info.full_name || info.name || targetKey}. Review details and click Assign to department.`);
        });
      },
    });
  };
  if (el('browse-btn')) el('browse-btn').onclick = openRepoBrowserHandler;
  if (el('browse-top-btn')) el('browse-top-btn').onclick = openRepoBrowserHandler;
  el('department').onchange = activate;
  el('mode').onchange = defaults;
  el('items').onchange = () => run(() => open(el('items').value));
  el('file').onchange = () => run(file);
  el('implement').onclick = () => run(implement);
  for (const action of ['draft','save','inspect','approve','close','merge','pr']) {
    el(action).onclick = () => run(async () => {
      const edit = ['draft','save'].includes(action);
      if (edit && selectedFile !== el('file').value) throw Error('Select an editable text file.');
      const question = {merge:'Update main in ' + item.name + ' to ' + item.head + '?',
        pr:'Publish approved revision ' + item.head + ' as a pull request on ' + item.name + '?',
        approve:'Approve ' + item.head + ' for ' + item.name + '?',
        close:'Close this assignment without merging?',
        inspect:'Send this diff to the Quality model for review?',
        draft:'Send the selected material to the department model and save its draft?'};
      if (question[action] && !window.confirm(question[action])) { message(''); return; }
      const changes = edit ? {path: selectedFile || el('path').value} : {};
      if (action === 'draft') Object.assign(changes, {context:selectedFile,instructions:el('instructions').value});
      if (action === 'save') changes.content = el('content').value;
      await post(action, changes);
    });
  }
  const panel = document.getElementById('repository-work');
  new MutationObserver(() => {
    if (!data && panel.dataset.domainVisible === '1' && !loading) run(() => refresh());
  }).observe(panel, {attributes:true, attributeFilter:['data-domain-visible']});
  return {populate, loaded: () => !!data || loading};
};
