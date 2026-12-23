/* Keep live choices keyed by server IDs. Free-form fields retain a custom option. */
window.createGuidedDesk = function (headers) {
  const el = id => document.getElementById(id);
  function options(select, rows, placeholder = 'Choose…') {
    const value = select.value;
    if (select.options.length === rows.length + 1 && select.options[0].text === placeholder &&
        rows.every((r,i) => select.options[i+1].value === r.id && select.options[i+1].text === (r.name || r.id))) return;
    select.replaceChildren(new Option(placeholder, ''), ...rows.map(row =>
      new Option(row.name || row.id, row.id)));
    rows.forEach((row,i) => {
      if (row.department) select.options[i+1].dataset.department = row.department;
    });
    if (rows.some(row => row.id === value)) select.value = value;
  }
  function presets(id, label, rows) {
    const field = el(id);
    let select = el(id + '-presets');
    if (!select) {
      select = document.createElement('select');
      select.id = id + '-presets';
      select.setAttribute('aria-label', label);
      field.before(select);
      select.onchange = () => {
        field.value = select.value;
        field.hidden = !!select.value;
        if (!select.value) field.focus();
      };
      field.form.addEventListener('reset', () => { field.hidden = false; });
    }
    options(select, rows, label + ' / custom');
    if (!select.value) field.hidden = false;
  }
  const due = (id) => {
    const field = el(id);
    const select = document.createElement('select');
    select.setAttribute('aria-label', 'Due date shortcut');
    field.before(select);
    options(select, [1, 3, 7, 14, 30].map(n => ({id: String(n), name: n === 1 ? 'Tomorrow' : 'In ' + n + ' days'})), 'Custom date');
    select.onchange = () => {
      const d = new Date();
      d.setDate(d.getDate() + Number(select.value));
      d.setHours(17, 0, 0, 0);
      field.value = select.value ? new Date(+d - d.getTimezoneOffset()*60000).toISOString().slice(0, 16) : '';
    };
    field.oninput = () => { select.value = ''; };
  };
  ['xd-due', 'objective-due-at', 'gov-del-expires'].forEach(due);
  let departments = [];
  let cross = null;
  function delivery() {
    const available = (cross?.departments || departments)
      .filter(d => d.dispatchable !== false && d.id !== el('xd-requesting').value);
    options(el('xd-delivering'), available, 'Choose delivery team…');
  }
  el('xd-requesting').onchange = delivery;
  el('xd-project').onchange = async () => {
    const project = el('xd-project').value;
    cross = null;
    delivery();
    for (const id of ['xd-brief', 'xd-accept', 'xd-subject']) el(id).value = '';
    for (const id of ['xd-template','xd-criteria']) options(el(id), [], 'Custom');
    if (!project) return;
    try {
      const response = await fetch('/api/v1/projects/' + encodeURIComponent(project) + '/request-options', {headers: headers()});
      if (!response.ok) throw new Error('Could not load project options');
      const data = await response.json();
      if (project !== el('xd-project').value) return;
      cross = data;
      delivery();
      for (const [id, field, key] of [['xd-template','xd-brief','brief'], ['xd-criteria','xd-accept','acceptance_criteria']]) {
        const templates = data.fields[key].templates;
        options(el(id), templates.map(t => ({id:t.id, name:t.label})), 'Custom');
        el(id).onchange = () => {
          const t = templates.find(item => item.id === el(id).value);
          el(field).value = t?.body || '';
          if (key === 'brief') el('xd-subject').value = t?.label || '';
        };
        el(field).oninput = () => { el(id).value = ''; };
      }
    } catch (error) {
      el('cross-dept-create-form').querySelector('span').textContent = error.message;
    }
  };
  el('cross-dept-create-form').addEventListener('reset', () => { cross = null; });
  return {
    populate(projects, org, packs, divisions, people) {
      departments = org.filter(d => d.status !== 'retired');
      const staff = people.filter(e => e.status !== 'inactive').map(e => ({
        id:e.employee_id || e.id, department:e.position_id?.split(':')[0], name:[e.display_name || e.employee_id || e.id,e.position_id].filter(Boolean).join(' · ')
      }));
      for (const id of ['dispatch-project','xd-project','esc-project','brief-project-id']) {
        options(el(id), projects, projects.length ? 'Choose project…' : 'Enroll a project first');
      }
      if (el('meeting-project')) {
        options(el('meeting-project'), projects, 'New Project Brainstorm (no existing project needed)');
      }
      for (const id of ['xd-requesting','esc-dept','desk-appoint-department','desk-create-pos-dept']) options(el(id), departments);
      delivery();
      options(el('desk-vacate-department'), departments.filter(d => d.seat?.principal_id));
      options(el('division-pack-id'), packs.map(p => ({id:p.id, name:p.industry})));
      options(el('objective-division'), divisions);
      const positions = departments.flatMap(d => d.positions || []).filter(p => p.status === 'active');
      options(el('desk-position-id'), positions);
      options(el('desk-position-reports-to'), departments.flatMap(d => d.seat ? [{id:d.seat.id, name:d.name + ' · ' + d.seat.title}] : []), 'No reporting seat');
      options(el('desk-release-assignment'), departments.flatMap(d => (d.assignments || []).map(a => ({id:a.id, name:a.position_id + ' · ' + a.principal_id}))));
      for (const id of ['desk-appoint-principal','desk-position-principal','gov-del-grantee']) presets(id, 'Employee', staff);
      presets('hire-emp-pos','Position',positions);
      presets('desk-dept-room','Room type',[...new Set(departments.map(d => d.room_type))].map(id => ({id})));
      presets('xd-budget-owner','Budget owner',[{id:'owner',name:'Owner'}, ...departments, ...staff]);
      presets('xd-escalation','Escalate to',[{id:'owner',name:'Owner'}, ...staff]);
      presets('xd-budget','Budget',[0,100,300,500,1000,5000].map(n => ({id:String(n),name:'$'+(n/100).toFixed(2)})));
      presets('objective-target','Target',[1,3,5,10].map(n => ({id:JSON.stringify({accepted_artifacts:n}),name:n+' accepted artifacts'})));
      presets('gov-del-projects','Project',projects);
      presets('gov-del-actions','Actions',['draft','review','draft,review','prepare_pr','work.assign'].map(id => ({id})));
      for (const picker of document.querySelectorAll('#meeting-form .attendee')) options(picker,staff,picker.required ? 'Choose employee…' : 'Optional');
    }
  };
};
