/* FS-Corporation: Today, Office, Projects and People.
 * Every figure and sentence comes from persisted API data; nothing here is made up.
 */
(function (global) {
  'use strict';

  const A = global.FSApp;
  const { S, pages, acts, forms, get, send, can, go, changed, dialog, closeDialog, dlgHead, dlgFoot, confirm, toast } = A;
  const { esc, cap, words, title, plural, usd, day, clock, ic, btn, seg, hd, ico, row, list, card, col, two, sec, kv, kvh, link, pill, num, bar, empty, fld, face } = A.ui;
  const enc = encodeURIComponent;
  const items = (k, f) => ((S.d[k] || {})[f || 'items'] || []);

  // ---------------------------------------------------------------- lookups
  const depts = () => items('org', 'departments').slice().sort((a, b) => (a.display_order || 0) - (b.display_order || 0));
  const dept = (id) => depts().find((x) => x.id === id);
  const deptName = (id) => { const d = dept(id); return d ? d.name : words(id); };
  const staff = () => items('people', 'employees').filter((e) => e.status !== 'retired' && e.status !== 'inactive');
  const person = (id) => staff().find((x) => x.id === id);
  const personDept = (p) => String(p.position_id || '').split(':')[0];
  const personJob = (p) => String(p.position_id || '').split(':')[1] || p.headline || 'No job set';
  const projects = () => items('projects', 'projects');
  const projName = (id) => title(id);
  /** Someone as the owner knows them: a person, a department, or the owner. */
  function who(id) {
    if (!id) return 'Nobody yet';
    const p = person(id);
    if (p) return p.display_name;
    const d = String(id).split(':')[0];
    if (dept(d)) return deptName(d);
    if (id === 'ceo' || id === 'owner') return 'You';
    return words(id);
  }
  const seatFilled = (d) => !!(d.seat && d.seat.principal_id);
  const isOpen = (d) => d.status === 'active' && seatFilled(d);
  const sessions = () => items('activity');
  const openQuestions = () => items('inbox').filter((x) => x.status === 'open');
  function doing(a) {
    const on = a.project_id ? projName(a.project_id) : '';
    if (a.kind === 'review') return on ? 'Checking work on ' + on : 'Checking work';
    if (a.kind === 'meeting') return on ? 'In a meeting about ' + on : 'In a meeting';
    if (a.kind === 'cross_department') return 'Working with another department';
    if (a.kind === 'context_request') return 'Asking for more detail';
    return on ? 'Working on ' + on : 'Working';
  }
  const TASK = {
    queued: ['Not started', ''], leased: ['Working', 'a'], running: ['Working', 'a'], produced: ['Ready to check', 'w'], accepted: ['Finished', 'a'],
    done: ['Finished', 'a'], cancelled: ['Stopped', ''], failed: ['Failed', 'w'], queued_for_head: ['Waiting for the head', ''],
    blocked_vacant_head: ['Nobody in charge', 'w'], assigned: ['Handed out', 'a'], review: ['Being checked', 'a'],
  };
  const taskPill = (s) => { const t = TASK[s] || [words(s), '']; return pill(t[0], t[1]); };
  function taskName(t) {
    const id = t.id || t.task_id || '';
    if (/^dispatch-/.test(id)) return 'Work for ' + projName(t.project || t.project_id);
    return words(id);
  }

  // ---------------------------------------------------------------- rules (policy)
  const policy = () => (S.d.gov && (S.d.gov.policy || S.d.gov.current_policy)) || {};
  function ruleChanges(from, to) {
    const out = [];
    const a = (from && from.grants) || {}; const b = (to && to.grants) || {};
    if (from && to && to.company_budget_cents !== undefined && from.company_budget_cents !== to.company_budget_cents) {
      out.push({ who: 'The whole company', what: 'company', label: 'Practice budget', from: usd(from.company_budget_cents, 1), to: usd(to.company_budget_cents, 1) });
    }
    new Set(Object.keys(a).concat(Object.keys(b))).forEach((k) => {
      const x = a[k]; const y = b[k];
      if (!x) { out.push({ who: who(k), what: 'new', label: 'May work without asking', from: 'No', to: 'Yes, up to ' + usd(y.per_action_cents, 1) + ' a task' }); return; }
      if (!y) { out.push({ who: who(k), what: 'gone', label: 'May work without asking', from: 'Yes', to: 'No' }); return; }
      if (x.per_action_cents !== y.per_action_cents) out.push({ who: who(k), what: 'per', label: 'A task, without asking you', from: usd(x.per_action_cents, 1), to: usd(y.per_action_cents, 1), up: y.per_action_cents > x.per_action_cents });
      if (x.budget_cents !== y.budget_cents) out.push({ who: who(k), what: 'budget', label: 'In all', from: usd(x.budget_cents, 1), to: usd(y.budget_cents, 1) });
      [['actions', 'What they can do'], ['projects', 'Which projects'], ['requires_approval', 'Still asks you before']].forEach(([f, l]) => {
        const p = (x[f] || []).map(words).join(', ') || 'Nothing'; const q = (y[f] || []).map(words).join(', ') || 'Nothing';
        if (p !== q) out.push({ who: who(k), what: f, label: l, from: p, to: q });
      });
      if (x.expires_at !== y.expires_at) out.push({ who: who(k), what: 'until', label: 'Lasts until', from: day(x.expires_at) || 'No end', to: day(y.expires_at) || 'No end' });
    });
    return out;
  }
  const proposal = (id) => items('gov', 'proposals').find((x) => x.id === id);
  function ruleLine(p) {
    const c = p && p.body ? ruleChanges(policy(), p.body) : [];
    if (c.length === 1 && c[0].what === 'per') return `Spend up to ${c[0].to} a task without asking. Today it’s ${c[0].from}`;
    if (c.length) return `${c[0].who}: ${c[0].label.toLowerCase()}, ${c[0].from} to ${c[0].to}` + (c.length > 1 ? `, and ${c.length - 1} more` : '');
    return (p && p.reason) || '';
  }

  // ---------------------------------------------------------------- what needs the owner
  function levelName(empId, levelId) {
    const l = ((S.ladders || {})[empId] || {}).levels || [];
    const x = l.find((y) => y.id === levelId);
    return x ? 'level ' + x.level_index : words(levelId).toLowerCase();
  }
  function needs() {
    const out = [];
    openQuestions().forEach((x) => out.push({
      go: 'today/question/' + enc(x.id), i: 'q', c: 'w', b: 'Answer',
      t: `${deptName(x.department_id)} ${x.kind === 'feedback' ? 'has feedback for you' : x.kind === 'escalation' ? 'needs your help' : 'has a question'}`,
      s: (x.project_id ? projName(x.project_id) + ': ' : '') + x.subject, short: x.subject, dept: x.department_id, project: x.project_id,
    }));
    items('decisions').forEach((x) => {
      const k = x.kind;
      if (k === 'policy') { const p = proposal(x.id); out.push({ go: 'today/rule/' + enc(x.id), i: 'doc', b: 'Review', t: `${p ? who(p.author) : 'Someone'} wants a rule changed`, s: ruleLine(p) || x.summary || x.title }); }
      else if (k === 'consultant') out.push({ go: 'today/idea/' + enc(x.id), i: 'idea', b: 'Review', t: 'Your consultant has a suggestion', s: x.title });
      else if (k === 'expansion') out.push({ go: 'today/room/' + enc(x.id), i: 'room', b: 'Review', t: 'A new room for ' + (x.project_id ? projName(x.project_id) : 'finished work'), s: x.title });
      else if (k === 'project_kickoff') out.push({ go: 'today/kickoff/' + enc(x.id), i: 'idea', c: 'a', b: 'Review', t: x.title || 'Project kickoff from Boardroom', s: x.summary || 'Approve plan and start work' });
      else out.push({ go: 'today', i: 'doc', b: 'Review', t: x.title, s: x.summary });
    });
    items('promotions').forEach((x) => {
      const p = person(x.employee_id) || { id: x.employee_id, display_name: who(x.employee_id) };
      out.push({ go: 'today/promotion/' + enc(x.id), face: p, b: 'Review', t: `${p.display_name} is up for a promotion`, s: `${p.position_id ? deptName(personDept(p)) + '. ' : ''}${cap(levelName(x.employee_id, x.from_level))} to ${levelName(x.employee_id, x.to_level)}` });
    });
    return out;
  }
  const needRow = (n, i) => row(n.face ? face(n.face, 42) : ico(n.i, n.c), n.t, n.s, btn(n.b, { c: i === 0 ? 'ok' : 'ok', go: n.go }));

  function spent() {
    const f = S.d.finance || {}; const p = f.open_budget_period;
    if (!p) return { period: null, cents: f.billed_cost_cents, limit: null, left: null, pct: null, label: 'Really spent so far' };
    const m = S.d.month && S.d.month.metrics;
    const inside = items('adjustments', 'adjustments').filter((a) => !a.created_at || (a.created_at >= p.period_start && a.created_at < p.period_end));
    // Credits are only known in detail on the Money page; elsewhere use the company-wide figure.
    const credit = S.d.adjustments ? inside.reduce((n, a) => n + Number(a.amount_cents || 0), 0) : Number(f.billed_adjustment_cents || 0);
    const cents = m ? Math.max(0, m.billed_cost_cents - credit) : null;
    const a = new Date(p.period_start); const b = new Date(p.period_end);
    const days = Math.max(0, Math.ceil((b - Date.now()) / 864e5));
    const span = (b - a) / 864e5;
    const month = span > 26 && span < 33;
    return { period: p, cents, credit, gross: m ? m.billed_cost_cents : null, limit: p.limit_cents, left: cents == null ? null : p.limit_cents - cents, days, month,
      name: month ? new Date(+a + 5 * 864e5).toLocaleDateString('en-US', { month: 'long' }) : 'This budget',
      pct: cents == null || !p.limit_cents ? null : Math.round(cents / p.limit_cents * 100) };
  }
  const firstOpen = () => S.loaded && !S.failed.conn && !S.failed.people && !S.failed.hq && !staff().length && !items('hq', 'floorplans').length && !projects().length;

  function index() {
    const out = [['today', 'Today', 'What needs your OK'], ['office', 'Office', 'See the building, Boardroom and audio'], ['office/rooms', 'Change the rooms', 'Office'],
      ['projects', 'Projects', 'Work under way, wizard and repos'], ['projects/locks', 'Locked items', 'Fix and unlock items holding up jobs'], ['projects/goals', 'Goals', 'Projects and office metrics'], ['projects/news', 'News', 'Projects'], ['projects/new', 'New project', 'Projects'],
      ['people', 'Staff', 'People'], ['people/departments', 'Departments', 'People'], ['people/hire', 'Hire', 'People, fill all open positions'],
      ['money', 'This month', 'Money, spending'], ['money/bills', 'Bills', 'Money, statements, credits, refunds'], ['money/limits', 'Limits', 'Money'],
      ['money/investments', 'Investments', 'Portfolios, charts, pretend money & broker connectors'],
      ['settings', 'AI', 'Settings, models, keys'], ['settings/rules', 'Rules', 'Settings, permissions'], ['settings/phones', 'Phones', 'Settings, pair a phone'],
      ['settings/connections', 'Connections', 'Settings, GitHub, news sources, keys'], ['settings/system', 'System', 'Settings, history, computers, updates'], ['settings/advanced', 'Advanced', 'Every detailed control'],
      ['settings/advanced/repos', 'Repositories', 'Department repos, local folders and GitHub PAT browser'], ['settings/advanced/metrics', 'Office metrics', 'Harmony, efficiency, quality and health'], ['settings/advanced/updates', 'Software updates', 'Check, verify and install updates']];
    projects().forEach((p) => out.push(['projects/' + enc(p.id), projName(p.id), 'Project. ' + (p.brief || '')]));
    staff().forEach((p) => out.push(['people/' + enc(p.id), p.display_name, `${personJob(p)}, ${deptName(personDept(p))}`]));
    depts().forEach((d) => out.push(['people/departments/' + enc(d.id), d.name, 'Department']));
    Object.keys(A.tools).forEach((k) => out.push(['settings/advanced/' + k, A.tools[k].t, 'Advanced. ' + A.tools[k].s]));
    return out;
  }

  // ---------------------------------------------------------------- Today
  function nowCard() {
    const q = new Set(openQuestions().map((x) => x.department_id));
    const by = new Map();
    sessions().forEach((a) => { if (a.department_id && !by.has(a.department_id)) by.set(a.department_id, a); });
    const busy = depts().filter((d) => q.has(d.id) || by.has(d.id));
    const quiet = depts().length - busy.length;
    return card(`<div class="sb"><h2>In the office</h2>${link('See the office', { go: 'office' })}</div>`
      + busy.slice(0, 6).map((d) => `<div class="kv"><b>${esc(d.name)}</b><span class="s ${q.has(d.id) ? 'w' : 'm'}">${esc(q.has(d.id) ? 'Waiting on you' : doing(by.get(d.id)))}</span></div>`).join('')
      + (quiet ? `<div class="kv"><b>${esc(busy.length ? plural(quiet, 'more department') : plural(quiet, 'department'))}</b><span class="m s">Quiet</span></div>` : ''));
  }
  function moneyCard() {
    const m = spent(); const c = (S.d.dash || {}).company || S.d.company || {};
    return card(`<div class="sb"><h2>${m.period && m.month ? 'Money this month' : 'Money'}</h2>${link('See the money', { go: 'money' })}</div><div class="big">${esc(usd(m.cents))}</div><div class="m s">${m.period ? `really spent, of a ${esc(usd(m.limit, 1))} limit` : 'really spent so far. No monthly limit is set'}</div>${m.pct == null ? '' : `<div class="gap">${bar(m.pct)}</div>`}`
      + (c.reserved_cents == null ? '' : kv('Set aside for work under way', usd(c.reserved_cents), 'n')) + kv('Practice money used', usd(c.simulated_spend_cents), 'n'));
  }
  pages.today = function today(main, kind, id) {
    if (kind && details[kind]) return details[kind](id);
    if (firstOpen()) return pages.first();
    const n = needs();
    const lk = S.d.locks || {}; const totalLocks = Number(lk.total_locked_items || 0);
    const lockAlert = totalLocks ? card(`<div class="fl">${ico('lock', 'w')}<div class="t"><h2>${esc(plural(totalLocks, 'locked item'))} holding up ${esc(plural(lk.affected_projects_count || 1, 'job'))}</h2><p class="m s">Fix them one by one or use a text prompt to unlock and finish everything at once.</p></div>${btn('Fix locked items', { c: 'pri', go: 'projects/locks' })}</div>`, 'lock-banner') : '';
    const checking = sessions().filter((a) => a.kind === 'review');
    const soon = checking.length ? card(`<div class="fl">${ico('clock')}<div><h2>Coming back to you soon</h2><p class="m s">${esc(checking.map((a) => `${deptName(a.department_id)} is ${doing(a).toLowerCase().replace(/ on (.*)$/, () => (a.project_id ? ' on ' + projName(a.project_id) : ''))}`).slice(0, 2).join('. '))}. You’ll get it when it passes.</p></div></div>`) : '';
    return hd(n.length ? `${plural(n.length, 'thing')} ${n.length === 1 ? 'needs' : 'need'} your OK` : 'Nothing needs you right now',
      A.isPaused() ? 'The company is paused. You can still answer; work starts when you open again.' : n.length ? 'Everything else is moving. Nothing on this list happens until you say so.' : 'When someone has a question or needs your OK, it shows up here.')
      + two(col(lockAlert, n.length ? list(...n.map(needRow)) : empty('You’re all caught up', projects().length ? 'Work carries on without you.' : 'Give the company something to do.', btn(projects().length ? 'See the projects' : 'New project', { c: 'ok', go: projects().length ? 'projects' : 'projects/new' })), soon,
        `<div class="fl wrap">${btn('Write a note to yourself', { act: 'note', scope: 'owner.escalate', i: 'plus' })}${btn('Investments lab', { i: 'chart', go: 'money/investments' })}${btn('Ask your consultant for ideas', { go: 'settings/advanced/consultant' })}</div>`), col(nowCard(), moneyCard()));
  };

  const back = ['today', 'Today'];
  const gone = () => hd('That’s been taken care of', 'It isn’t waiting for you any more.', btn('Back to Today', { c: 'pri', go: 'today' }), back);
  const about = (...x) => card(`<h2>About this</h2>${x.join('')}`);
  const details = {
    question(id) {
      const q = items('inbox').find((x) => x.id === id);
      if (!q || q.status !== 'open') return gone();
      const by = deptName(q.department_id);
      return hd(q.subject, q.created_at ? `${by} asked ${A.ui.ago(q.created_at)}.` : `${by} asked.`, '', back)
        + two(col(card(`<h2>What ${esc(by)} said</h2><p class="say">${esc(q.body)}</p>`),
          card(`<form data-form="answer"><input type="hidden" name="id" value="${esc(id)}"/>${fld('Your answer', 'response', { lines: 5, req: true })}<p class="err" role="alert"></p><div class="sb"><span class="m s">${esc(by)} gets this right away.</span>${btn('Send the answer', { c: 'pri', submit: true, scope: 'company.pause' })}</div></form>`)),
        about(kv('Asked by', by), q.project_id ? kvh('Project', link(projName(q.project_id), { go: 'projects/' + enc(q.project_id) })) : '', kv('Kind', { escalation: 'Needs your help', approval_needed: 'Needs an answer', feedback: 'Feedback' }[q.kind] || words(q.kind))));
    },
    rule(id) {
      const p = proposal(id);
      if (!p || p.status !== 'pending') return gone();
      const c = ruleChanges(policy(), p.body); const one = c.length === 1 && c[0].what === 'per' ? c[0] : null;
      const by = who(p.author);
      const change = one ? `<div class="swap"><div class="card"><span class="m s">Today</span><div class="big">${esc(one.from)}</div><span class="m">a task without asking you</span></div><span class="m">${ic('chev', 28)}</span><div class="card new"><span class="m s">If you approve</span><div class="big a">${esc(one.to)}</div><span class="m">a task without asking you</span></div></div>`
        : c.length ? c.map((x) => `<div class="chg"><b>${esc(x.who)}</b><div class="m s">${esc(x.label)}</div><div class="fl"><span>${esc(x.from)}</span><span class="m">${ic('chev', 18)}</span><b class="a">${esc(x.to)}</b></div></div>`).join('') : '<p class="m">This doesn’t change what anyone may do.</p>';
      return hd(`${by} wants a rule changed`, `“${p.reason}”`, '', back)
        + two(col(card(`<h2>What changes</h2>${change}`), card(`<h2>What stays the same</h2>${one ? kv('Anything over ' + one.to, 'Still asks you') : ''}${kv('Everyone else’s rules', 'No change')}`),
          `<p class="err" role="alert"></p><div class="fl">${btn('Approve the change', { c: 'pri', act: 'ruleYes', arg: id, scope: 'policy.approve' })}${btn('Say no', { act: 'ruleNo', arg: id, scope: 'policy.approve' })}<span class="m s">Saying no asks you for a short reason, so ${esc(by)} knows why.</span></div>`),
        about(kv('Asked by', by), kv('Takes effect', 'Right away'), kv('Undo it later', 'Settings, Rules'), `<div class="kv">${link('See the full rule text', { act: 'ruleText', arg: id })}</div>`));
    },
    idea(id) {
      const p = items('consultant', 'proposals').find((x) => x.id === id);
      if (!p || p.status !== 'pending') return gone();
      const b = p.body || {};
      return hd(b.title || 'A suggestion', 'From your consultant. It’s advice until you approve it.', '', back)
        + two(col(b.finding ? card(`<h2>What they noticed</h2><p class="say">${esc(b.finding)}</p>`) : '', b.recommendation ? card(`<h2>What they suggest</h2><p class="say">${esc(b.recommendation)}</p>`) : '',
          `<p class="err" role="alert"></p><div class="fl">${btn('Approve the suggestion', { c: 'pri', act: 'ideaYes', arg: id, scope: 'consultant.decide' })}${btn('Say no', { act: 'ideaNo', arg: id, scope: 'consultant.decide' })}</div>`),
        about(b.target_department ? kv('For', deptName(b.target_department)) : '', b.category ? kv('About', words(b.category)) : '', b.evidence ? `<div class="kv"><span class="m s">${esc(b.evidence)}</span></div>` : ''));
    },
    room(id) {
      const x = items('hq', 'expansions').find((e) => e.id === id) || {}; const d = items('decisions').find((e) => e.id === id && e.kind === 'expansion');
      if (!d) return gone();
      const pid = d.project_id || x.source_project;
      return hd(`A new room for ${projName(pid)}`, 'Finished projects can earn the company more space.', '', back)
        + two(col(card(`<h2>What happens</h2><p class="say">If you approve, Facilities may build the room and it appears in the office.</p>`),
          x.estimate_cents == null && d.summary === 'proposed' ? card(`<form data-form="roomCost"><input type="hidden" name="id" value="${esc(id)}"/><h2>Cost it first</h2>${fld('What will it cost, in practice money?', 'cost', { type: 'number', min: 0, step: '0.01', req: true, pre: '$' })}<div class="fl">${btn('Save the cost', { c: 'ok', submit: true, scope: 'facilities.propose' })}</div></form>`) : '',
          `<p class="err" role="alert"></p><div class="fl">${btn('Approve the room', { c: 'pri', act: 'roomYes', arg: id, scope: 'facilities.approve' })}${btn('Not now', { go: 'today' })}</div>`),
        about(kvh('Project', link(projName(pid), { go: 'projects/' + enc(pid) })), kv('Cost worked out', d.summary === 'costed' ? 'Yes' : 'Not yet'), x.estimate_cents == null ? '' : kv('Cost', usd(x.estimate_cents), 'n')));
    },
    promotion(id) {
      const x = items('promotions').find((p) => p.id === id);
      if (!x) return gone();
      const p = person(x.employee_id) || { id: x.employee_id, display_name: who(x.employee_id) };
      const ev = x.evidence || {};
      const facts = Object.keys(ev).filter((k) => ['number', 'string', 'boolean'].includes(typeof ev[k])).slice(0, 6);
      return hd(`Promote ${p.display_name}?`, `${cap(levelName(x.employee_id, x.from_level))} to ${levelName(x.employee_id, x.to_level)}.`, '', back)
        + two(col(card(`<div class="fl big-face">${face(p, 84)}<div><h3>${esc(p.display_name)}</h3><p class="m">${esc(p.position_id ? personJob(p) + ', ' + deptName(personDept(p)) : '')}</p></div></div>`),
          facts.length ? card(`<h2>Why</h2>${facts.map((k) => kv(words(k), typeof ev[k] === 'boolean' ? (ev[k] ? 'Yes' : 'No') : ev[k])).join('')}`) : '',
          `<p class="err" role="alert"></p><div class="fl">${btn('Promote', { c: 'pri', act: 'promote', arg: id, scope: 'organization.write' })}${btn('Not yet', { act: 'notYet', arg: id, scope: 'organization.write' })}</div>`),
        about(kv('Asked by', who(x.proposed_by)), kv('Asked', day(x.created_at) || 'Not known'), `<div class="kv">${link('See their page', { go: 'people/' + enc(p.id) })}</div>`));
    },
    kickoff(id) {
      const x = items('decisions').find((e) => e.id === id && e.kind === 'project_kickoff');
      if (!x) return gone();
      const plan = x.plan || {}; const budgets = plan.department_budgets || {}; const tasks = plan.tasks || [];
      const checks = (x.preflight && x.preflight.checks) || []; const deptsK = Object.keys(budgets);
      return hd(x.title || 'Project kickoff', x.summary || 'Synthesized from a Boardroom brainstorming meeting.', '', back)
        + `<form data-form="kickoffYes"><input type="hidden" name="id" value="${esc(id)}"/>`
        + two(col(plan.brief ? card(`<h2>Plan</h2><p class="say">${esc(plan.brief)}</p>${plan.acceptance_criteria ? kv('Done when', plan.acceptance_criteria) : ''}`) : '',
          deptsK.length ? card(`<h2>Practice budgets</h2><p class="m s">Adjust any department’s budget before starting.</p>${deptsK.map((did) => `<div class="kv"><label class="t"><b>${esc(deptName(did))}</b></label><span class="money"><span>$</span><input name="kb:${esc(did)}" type="number" min="0" step="0.50" value="${(Number(budgets[did] || 0) / 100).toFixed(2)}"/></span></div>`).join('')}`) : '',
          tasks.length ? card(`<h2>Initial tasks</h2>${tasks.map((t) => row(ico('box'), t.title || words(t.key || 'task'), `${deptName(t.department_id)}${t.brief ? '. ' + t.brief : ''}`, '', { c: 'c' })).join('')}`) : '',
          `<p class="err" role="alert"></p><div class="fl">${btn('Approve & start project', { c: 'pri', submit: true, scope: 'project.enroll' })}${btn('Dismiss', { act: 'kickoffNo', arg: id, scope: 'project.enroll' })}</div>`),
        about(x.project_id ? kv('Project', projName(x.project_id)) : '', kv('Total budget', usd(x.total_budget_cents), 'n'), checks.length ? checks.map((c) => kvh(c.label, pill(c.ok ? (c.auto_fixable ? 'Auto-ready' : 'Ready') : 'Needs setup', c.ok ? 'a' : 'w'))).join('') : ''))
        + '</form>';
    },
  };
  forms.kickoffYes = async (v) => {
    const x = items('decisions').find((e) => e.id === v.id && e.kind === 'project_kickoff');
    const edited = x && x.plan ? JSON.parse(JSON.stringify(x.plan)) : {};
    edited.department_budgets = Object.assign({}, edited.department_budgets || {});
    Object.keys(v).filter((k) => k.startsWith('kb:')).forEach((k) => { edited.department_budgets[k.slice(3)] = Math.max(0, Math.round((Number(v[k]) || 0) * 100)); });
    await send('POST', `meetings/decisions/${enc(v.id)}/decide`, { decision: 'approved', plan: edited });
    go(x && x.project_id ? 'projects/' + enc(x.project_id) : 'today'); await changed('Project approved and started.');
  };
  acts.kickoffNo = (id) => confirm('Dismiss this kickoff plan?', 'The transcript stays in Boardroom, and nothing starts.', 'Dismiss', async (v) => { await send('POST', `meetings/decisions/${enc(id)}/decide`, { decision: 'rejected', reason: (v && v.reason) ? v.reason.trim() : 'Dismissed by owner' }); closeDialog(); go('today'); await changed('Dismissed.'); }, { reason: 'Why not?' });
  forms.answer = async (v) => { await send('POST', `owner-inbox/${enc(v.id)}/respond`, { response: v.response.trim(), close: true }); go('today'); await changed('Your answer is on its way.'); };
  acts.ruleYes = async (id) => { await send('POST', `policy-proposals/${enc(id)}/decision`, { decision: 'approved' }); go('today'); await changed('The rule has changed.'); };
  acts.ruleNo = (id) => confirm('Say no to this change?', 'A short reason helps them ask better next time.', 'Say no', async (v) => { await send('POST', `policy-proposals/${enc(id)}/decision`, { decision: 'rejected', reason: v.reason.trim() }); go('today'); await changed('You said no. The rule stays as it was.'); }, { reason: 'Why not?' });
  acts.ruleText = async (id) => { const d = await get(`policy-proposals/${enc(id)}/diff`); dialog(`${dlgHead('The full rule text', 'As the company stores it.')}<pre class="raw">${esc(JSON.stringify(d.proposed || d, null, 2))}</pre><div class="fl end">${btn('Close', { act: 'close' })}</div>`, { wide: true }); };
  acts.ideaYes = async (id) => { await send('POST', `consultant-proposals/${enc(id)}/decision`, { decision: 'approved', reason: 'approved by the owner' }); go('today'); await changed('Approved.'); };
  acts.ideaNo = (id) => confirm('Say no to this suggestion?', 'Your consultant learns from the reason.', 'Say no', async (v) => { await send('POST', `consultant-proposals/${enc(id)}/decision`, { decision: 'rejected', reason: v.reason.trim() }); go('today'); await changed('You said no.'); }, { reason: 'Why not?' });
  acts.roomYes = async (id) => { await send('POST', `expansions/${enc(id)}/decision`, {}); go('today'); await changed('The room is approved.'); };
  forms.roomCost = async (v) => { await send('POST', 'expansions', { id: v.id, estimate_cents: Math.round(Number(v.cost) * 100) }); await changed('Cost saved.'); };
  acts.promote = async (id) => { await send('POST', `promotions/${enc(id)}/decision`, { decision: 'approved' }); if (S.route[0] === 'today') go('today'); await changed('Promoted.'); };
  acts.notYet = async (id) => { await send('POST', `promotions/${enc(id)}/decision`, { decision: 'rejected' }); if (S.route[0] === 'today') go('today'); await changed('Not this time.'); };
  const deptOpts = (first) => (first ? [['', first]] : []).concat(depts().map((d) => [d.id, d.name]));
  const projOpts = (first) => (first ? [['', first]] : []).concat(projects().map((p) => [p.id, projName(p.id)]));
  acts.note = () => dialog(`${dlgHead('Write a note to yourself', 'It joins your list on Today until you answer it.')}<form data-form="note">${fld('What’s it about?', 'subject', { req: true })}${fld('Details', 'body', { lines: 3, req: true })}<div class="g half">${fld('Department', 'department_id', { opts: deptOpts() })}${fld('Project', 'project_id', { opts: projOpts('None') })}</div>${fld('Kind', 'kind', { opts: [['approval_needed', 'Needs an answer'], ['escalation', 'Needs help'], ['feedback', 'Feedback']] })}${dlgFoot('Add to my list')}</form>`);
  forms.note = async (v) => { const p = { department_id: v.department_id, kind: v.kind, subject: v.subject.trim(), body: v.body.trim() }; if (v.project_id) p.project_id = v.project_id; await send('POST', 'owner-inbox', p); closeDialog(); await changed('Added to your list.'); };

  // ---------------------------------------------------------------- Office
  const rooms = () => items('hq', 'rooms').filter((r) => r.floorplan_id);
  const plans = () => items('hq', 'floorplans');
  const plan = () => plans().find((p) => p.id === (S.d.hq || {}).active_floorplan_id) || plans()[plans().length - 1];
  const roomName = (r) => r.label || (r.department_id ? deptName(r.department_id) : words(r.room_type));
  let view = '3d';
  let nowHidden = (() => { try { return localStorage.getItem('fs_office_now_hidden') === '1'; } catch (_) { return false; } })();
  function setNowHidden(flag) {
    nowHidden = Boolean(flag);
    try { localStorage.setItem('fs_office_now_hidden', nowHidden ? '1' : '0'); } catch (_) { /* ignore */ }
  }
  function rightNow() {
    const q = new Set(openQuestions().map((x) => x.department_id));
    const seen = new Set(); const out = [];
    openQuestions().forEach((x) => { if (!seen.has(x.department_id)) { seen.add(x.department_id); out.push([x.department_id, 'Waiting on you', 1]); } });
    sessions().forEach((a) => { if (a.department_id && !seen.has(a.department_id)) { seen.add(a.department_id); out.push([a.department_id, doing(a), 0]); } });
    return { out, working: new Set(sessions().map((a) => a.department_id).filter((d) => d && !q.has(d))).size, waiting: q.size };
  }
  function officeHead() {
    const n = rightNow(); const first = openQuestions()[0];
    const t = n.working ? `${plural(n.working, 'department')} ${n.working === 1 ? 'is' : 'are'} working` : 'The office is quiet';
    const s = `${first ? deptName(first.department_id) + ' is waiting on you. ' : ''}${plural(rooms().length, 'room')}${plan() ? ' on the ' + String(plan().name || 'main floor').toLowerCase() : ''}. Click a room to go in.`;
    return [t, s];
  }
  function nowList(hideable) {
    const r = rightNow().out.slice(0, 5);
    const head = hideable
      ? `<div class="sb now-hd"><h2>Right now</h2><button type="button" class="lk now-tog" data-act="toggleNow" aria-label="Hide Right now list">Hide</button></div>`
      : '<h2>Right now</h2>';
    return `${head}${r.length ? r.map((x) => {
      const room = rooms().find((y) => y.department_id === x[0]);
      return row(`<i class="dot ${x[2] ? 'warn' : ''}"></i>`, deptName(x[0]), x[1], '', room ? { c: 'c', go: 'office/room/' + enc(room.id) } : { c: 'c' });
    }).join('') : '<p class="m s">Nobody is working on anything at the moment.</p>'}`;
  }
  function nowToggleLabel() {
    const count = rightNow().out.length;
    return nowHidden ? (count ? `Right now (${count})` : 'Show Right now') : 'Hide Right now';
  }
  const engine = () => { try { return worldEngine; } catch (_) { return null; } }; // eslint-disable-line no-undef
  pages.office = function office(main, sub, id) {
    if (sub === 'rooms') return roomsPage();
    if (!rooms().length) {
      return hd('There’s no office yet', 'The company can work without one, but a floor lets you see who is doing what.')
        + two(card(`<h2>Start with a ready-made floor</h2><p class="m s">One room for each department. You can move, add and remove rooms afterwards.</p><p class="err" role="alert"></p><div class="fl">${btn('Open the office', { c: 'pri', act: 'floor', scope: 'organization.write' })}</div>`), '');
    }
    const inRoom = sub === 'room' && rooms().find((r) => r.id === id);
    const [t, s] = officeHead();
    const muted = !!(global.FSHqAudio && global.FSHqAudio.getState && global.FSHqAudio.getState().muted);
    const soundBtn = btn(muted ? 'Muted' : 'Sound', { i: muted ? 'mute' : 'vol', act: 'soundToggle', aria: muted ? 'Unmute campus audio' : 'Mute campus audio' });
    const voicesBtn = btn('Voices', { act: 'soundMixer' });
    const boardBtn = btn('Boardroom', { i: 'q', act: 'boardroom' });
    const nowToggleBtn = btn(nowToggleLabel(), { act: 'toggleNow', c: nowHidden ? 'ok' : '', aria: nowHidden ? 'Show Right now list' : 'Hide Right now list' });
    main.innerHTML = view === 'list' && !inRoom
      ? hd(t, s, seg([['3d', '3D', 'view'], ['plan', 'Plan', 'view'], ['list', 'List', 'view']], 'list') + boardBtn + btn('Change rooms', { i: 'room', go: 'office/rooms' }))
        + two(list(...rooms().map((r) => row(ico('room', r.status === 'active' ? 'a' : ''), roomName(r), `${words(r.room_type)}. ${plural((r.workers || []).length, 'person', 'people')}, room for ${r.capacity}`, r.status === 'active' ? '' : pill(r.status === 'planned' ? 'Planned' : 'Closed'), { go: 'office/room/' + enc(r.id), c: 'c' }))), card(nowList(false)))
      : `<div class="stage ${inRoom ? 'in-room' : ''}"></div>${inRoom ? `<div class="over ttl">${`<button type="button" class="bk" data-go="office">${ic('back', 18)}Whole floor</button>`}<h1 tabindex="-1">${esc(roomName(inRoom))}</h1><p class="m" id="fs-room-why"></p></div><aside class="side" id="fs-room"><p class="m">Getting the latest.</p></aside>`
        : `<div class="over ttl"><h1 tabindex="-1">${esc(t)}</h1><p class="m">${esc(s)}</p></div><div class="over tr">${seg([['3d', '3D', 'view'], ['plan', 'Plan', 'view'], ['list', 'List', 'view']], view === 'iso' ? '3d' : view)}${boardBtn}${btn('Change rooms', { i: 'room', go: 'office/rooms' })}</div><div class="over now card" id="fs-office-now" ${nowHidden ? 'hidden' : ''}>${nowList(true)}</div><div class="over bl">${btn('', { i: 'plus', act: 'zoom', arg: 'in', c: 'sq', aria: 'Closer' })}${btn('', { i: 'minus', act: 'zoom', arg: 'out', c: 'sq', aria: 'Further away' })}${btn('Whole floor', { act: 'zoom', arg: 'fit' })}${btn('View', { act: 'viewMenu', c: 'menu' })}${nowToggleBtn}${soundBtn}${voicesBtn}<div id="fs-view" class="card" hidden></div></div>`}`;
    const host = main.querySelector('.stage');
    if (host) {
      A.mount(host, ['hq-stage']);
      const w = engine();
      if (w) {
        w.setMode(inRoom ? '3d' : view);
        if (inRoom) { w.zoomToRoomById(inRoom.id); drawRoom(inRoom.id); } else { w.close3DHuds(true); w.fitCamera(); }
        w.resize3D();
      }
    }
    return undefined;
  };
  pages.office.live = (main) => {
    const now = main.querySelector('.now');
    if (now) {
      now.hidden = nowHidden;
      now.innerHTML = nowList(true);
      const tBtn = main.querySelector('.over.bl [data-act="toggleNow"]');
      if (tBtn) { tBtn.textContent = nowToggleLabel(); tBtn.classList.toggle('ok', nowHidden); }
      const [t, s] = officeHead();
      main.querySelector('.ttl h1').textContent = t; main.querySelector('.ttl p').textContent = s;
    } else if (S.route[1] === 'room') drawRoom(S.route[2]);
    else if (!main.querySelector('form.dirty')) { delete main.dataset.at; A.draw(true); }
  };
  acts.toggleNow = () => {
    setNowHidden(!nowHidden);
    const panel = document.getElementById('fs-office-now');
    if (panel) panel.hidden = nowHidden;
    const tBtn = document.querySelector('#fs-main .over.bl [data-act="toggleNow"]');
    if (tBtn) {
      tBtn.textContent = nowToggleLabel();
      tBtn.classList.toggle('ok', nowHidden);
      tBtn.setAttribute('aria-label', nowHidden ? 'Show Right now list' : 'Hide Right now list');
    }
    const vBox = document.getElementById('fs-view');
    if (vBox && !vBox.hidden) { vBox.hidden = true; acts.viewMenu(); }
  };
  // Clicks in the building open this app's pages, except in the detailed office tool.
  global.FSAppOpen = (kind, id) => {
    if (S.route[0] !== 'office') return false;
    if (kind === 'room') go('office/room/' + enc(id));
    if (kind === 'person') go('people/' + enc(id));
    return true;
  };
  // The detailed panels open a person or room in a card that lives in the office panel. Elsewhere, use this app's own page.
  const showCard = global.openWorkerCard;
  global.openWorkerCard = (id) => (S.route[1] === 'advanced' && S.route[2] !== 'office' ? go('people/' + enc(id)) : showCard(id));
  acts.view = (v) => { view = v; delete document.getElementById('fs-main').dataset.at; A.draw(false); };
  acts.zoom = (v) => document.getElementById('hq-zoom-' + v).click();
  acts.floor = async () => { await send('POST', 'floorplans/default', {}); await changed('The office is open.'); if (S.route[0] === 'office') go('office'); };
  acts.viewMenu = () => {
    const box = document.getElementById('fs-view');
    if (!box.hidden) { box.hidden = true; return; }
    box.hidden = false;
    const mir = (label, sel) => `<div class="lb">${label}</div><div class="fl wrap">${[...document.querySelectorAll(sel)].map((b, i) => `<button type="button" class="tog ${b.classList.contains('active') ? 'on' : ''}" data-act="mirror" data-arg="${esc(sel)}|${i}">${esc({ Isometric: 'Flat 3D', Cosmic: 'Night', Activity: 'What’s happening', Grid: 'Floor lines', Labels: 'Names', Motion: 'Less motion', 'Reduced motion': 'Less motion', 'Auto-orbit': 'Turn slowly', Orbit: 'Normal', 'Low angle': 'Low', Aerial: 'From above' }[b.textContent] || b.textContent)}</button>`).join('')}</div>`;
    box.innerHTML = (plans().length > 1 ? fld('Floor', 'floor', { opts: plans().map((p) => [p.id, p.name]), v: document.getElementById('hq-floor-select').value }) : '')
      + mir('Look from', '[data-hq-3d-preset],#hq-3d-autorotate') + mir('Light', '[data-hq-3d-theme]') + mir('Show', '[data-hq-layer]')
      + `<div class="lb">Also</div><div class="fl wrap"><button type="button" class="tog ${!nowHidden ? 'on' : ''}" data-act="toggleNow">Right now list</button><button type="button" class="tog ${view === 'iso' ? 'on' : ''}" data-act="view" data-arg="${view === 'iso' ? '3d' : 'iso'}">Simple drawing</button><button type="button" class="tog" data-act="fullScreen">Full screen</button><button type="button" class="tog ${document.getElementById('hq-stage').classList.contains('show-extras') ? 'on' : ''}" data-act="extras">Live feed and small map</button></div><p class="m s">Drag to turn. Scroll to go closer. Click a person to talk to them.</p>`;
    const f = box.querySelector('[name=floor]');
    if (f) f.addEventListener('change', () => { const s = document.getElementById('hq-floor-select'); s.value = f.value; s.dispatchEvent(new Event('change')); });
  };
  acts.mirror = (arg) => { const [sel, i] = arg.split('|'); document.querySelectorAll(sel)[Number(i)].click(); const b = document.getElementById('fs-view'); b.hidden = true; acts.viewMenu(); };
  acts.fullScreen = () => engine() && engine().toggleFullscreenStage();
  acts.extras = () => { document.getElementById('hq-stage').classList.toggle('show-extras'); const b = document.getElementById('fs-view'); b.hidden = true; acts.viewMenu(); };
  acts.boardroom = () => {
    if (view === 'list') { view = '3d'; delete document.getElementById('fs-main').dataset.at; A.draw(false); }
    const t = document.getElementById('meeting-toggle');
    if (t) t.click();
  };
  function syncSoundBtn(aState) {
    const el = document.querySelector('#fs-main [data-act="soundToggle"]');
    if (!el) return;
    const st = aState || (global.FSHqAudio && global.FSHqAudio.getState && global.FSHqAudio.getState()) || {};
    const muted = Boolean(st.muted);
    el.innerHTML = `${ic(muted ? 'mute' : 'vol', 18)}${muted ? 'Muted' : 'Sound'}`;
    el.setAttribute('aria-label', muted ? 'Unmute campus audio' : 'Mute campus audio');
  }
  if (global.FSHqAudio && global.FSHqAudio.subscribe) global.FSHqAudio.subscribe(syncSoundBtn);
  acts.soundToggle = () => {
    const t = document.getElementById('hq-audio-toggle');
    if (t) t.click();
    else if (global.FSHqAudio && global.FSHqAudio.toggleMuted) global.FSHqAudio.toggleMuted();
    syncSoundBtn();
  };
  acts.soundMixer = () => {
    const m = document.getElementById('hq-audio-mixer-btn');
    if (m) m.click();
  };

  async function drawRoom(id) {
    const host = document.getElementById('fs-room');
    if (!host) return;
    let d;
    try { d = await get('headquarters/rooms/' + enc(id)); } catch (e) { host.innerHTML = `<p class="m">${esc(e.message)}</p>`; return; }
    if (!document.contains(host)) return;
    const dep = d.room.department_id; const q = openQuestions().find((x) => x.department_id === dep);
    document.getElementById('fs-room-why').textContent = d.purpose || '';
    const work = (d.tasks || []).filter((t) => t.status !== 'accepted'); const done = (d.tasks || []).filter((t) => t.status === 'accepted').length;
    const line = (d.queue || []).filter((x) => x.status === 'queued'); const now = d.activity || [];
    const ais = [...new Set((d.model_assignments || d.models || []).map((m) => A.aiName(m.profile_id)))];
    host.innerHTML = col(q ? card(`<div class="fl"><span class="w">${ic('q')}</span><div class="t"><h2>Waiting on you</h2><p class="m s">${esc(q.subject)}</p></div>${btn('Answer', { c: 'ok', go: 'today/question/' + enc(q.id) })}</div>`) : '',
      card(`<h2>Who’s here</h2>${(d.staff || []).length ? d.staff.map((p) => { const a = now.find((x) => (x.participants || []).includes(p.id)); const hBadge = (p.is_human || p.employee_type === 'human') ? pill('Human', 'h') : ''; return row(face(p), p.display_name, personJob(p) + (a ? '. ' + doing(a) : ''), hBadge, { go: 'people/' + enc(p.id), c: 'c' }); }).join('') : `<p class="m s">Nobody works here yet.</p>${btn('Hire someone', { c: 'ok wide', go: 'people/hire' })}`}${(d.staff || []).length ? '<p class="m s">Being here doesn’t mean an AI is running.</p>' : ''}`),
      (d.meetings || []).length ? card(`<h2>Meetings</h2>${d.meetings.map((m) => row('', m.title || m.subject || words(m.kind), (m.participants || []).map(who).join(', '), '', { c: 'c' })).join('')}`) : '',
      card(`<h2>Their work</h2>${work.slice(0, 5).map((t) => kvh(taskName(t), taskPill(t.status))).join('')}${kv('Waiting in line', line.length ? plural(line.length, 'piece') : 'Nothing')}${kv('Finished', plural(done, 'piece'))}`),
      card(`<h2>About this room</h2>${dept(dep) ? kv('In charge', seatFilled(dept(dep)) ? dept(dep).head_title : 'Nobody yet') : ''}${ais.length ? kv('Thinks with', ais.join(', ')) : ''}${kv('Set aside', usd(d.costs.reserved_cents), 'n')}${kv('Practice money used', usd(d.costs.simulated_spend_cents), 'n')}<div class="kv">${link('Open the detailed view', { act: 'roomTools', arg: id })}</div>`),
      `<div class="fl wrap">${dep ? btn('See the department', { go: 'people/departments/' + enc(dep) }) : ''}${d.room.source_expansion_id ? '' : btn('Remove the room', { c: 'pl', act: 'roomGone', arg: id, scope: 'organization.write' })}</div>`);
    A.fillFaces(host);
  }
  acts.roomTools = (id) => { go('settings/advanced/office'); setTimeout(() => openRoom(id).then(() => document.getElementById('room-detail').scrollIntoView({ block: 'start' })), 400); }; // eslint-disable-line no-undef
  acts.roomGone = (id) => {
    const r = rooms().find((x) => x.id === id);
    confirm(`Remove the ${roomName(r)} room?`, 'The people and the department stay. Only the room goes.', 'Remove the room', async () => { await send('DELETE', `floorplans/${enc(r.floorplan_id)}/rooms/${enc(id)}`, {}); closeDialog(); go(S.route[1] === 'rooms' ? 'office/rooms' : 'office'); await changed('The room is gone.'); }, { danger: true });
  };

  let cell = null; let picked = null;
  function roomsPage() {
    const p = plan();
    if (!p) return hd('Change the rooms', 'Open the office first.', btn('Open the office', { c: 'pri', act: 'floor', scope: 'organization.write' }), ['office', 'Office']);
    const mine = rooms().filter((r) => r.floorplan_id === p.id);
    const used = new Set(); mine.forEach((r) => { for (let x = 0; x < r.width; x += 1) for (let y = 0; y < r.height; y += 1) used.add((r.grid_x + x) + ',' + (r.grid_y + y)); });
    let cells = '';
    for (let y = 0; y < p.grid_rows; y += 1) for (let x = 0; x < p.grid_cols; x += 1) {
      if (!used.has(x + ',' + y)) {
        const on = cell && cell[0] === x && cell[1] === y;
        cells += `<button type="button" class="slot ${on ? 'on' : ''}" style="grid-column:${x + 1};grid-row:${y + 1}" data-act="slot" data-arg="${x},${y}" data-slot="${x},${y}">${on ? `<span class="fl">${ic('plus')}New room</span>` : picked ? 'Move here' : 'Empty'}</button>`;
      }
    }
    const blocks = mine.map((r) => `<button type="button" draggable="true" data-room="${esc(r.id)}" data-act="pickRoom" data-arg="${esc(r.id)}" class="card rm ${picked === r.id ? 'on' : ''}" style="grid-column:${r.grid_x + 1}/span ${r.width};grid-row:${r.grid_y + 1}/span ${r.height}"><h2>${esc(roomName(r))}</h2><span class="m s">Room for ${esc(r.capacity)}</span></button>`).join('');
    const sel = mine.find((r) => r.id === picked);
    const types = [...new Set(depts().map((d) => d.room_type).filter(Boolean))];
    const have = new Set(mine.map((r) => r.department_id)); const first = depts().find((d) => !have.has(d.id)) || depts()[0] || {};
    const side = sel ? card(`<h2>${esc(roomName(sel))}</h2><p class="m s">Click an empty space to move it there.</p>${kv('Kind of room', words(sel.room_type))}${kv('Seats', sel.capacity)}<div class="col">${btn('Go in', { c: 'wide', go: 'office/room/' + enc(sel.id) })}${sel.department_id ? btn('Edit dept & auto-hire with AI Chat', { c: 'ok wide', i: 'q', act: 'openArchitect', arg: 'department|' + sel.department_id, scope: 'organization.write' }) : ''}${sel.source_expansion_id ? '' : btn('Remove the room', { c: 'stop wide', act: 'roomGone', arg: sel.id, scope: 'organization.write' })}${btn('Leave it where it is', { c: 'pl wide', act: 'pickRoom', arg: '' })}</div>`)
      : card(`<h2>New room</h2><p class="m s">Add a room for an existing department, or chat with the AI Architect to design a new department (rules, context, goals) and auto-hire ideal staff.</p><div style="margin:10px 0 14px">${btn(cell ? `Build with AI Architect at (${cell[0] + 1}, ${cell[1] + 1})` : 'Build new room & dept with AI Chat', { c: 'ok wide', i: 'q', act: 'roomArchitect', scope: 'organization.write' })}</div><form data-form="room" class="col"><input type="hidden" name="plan" value="${esc(p.id)}"/>${fld('Who is it for', 'department_id', { opts: deptOpts('Everyone'), v: first.id })}${fld('Kind of room', 'room_type', { opts: types.map((t) => [t, words(t)]), v: first.room_type })}${fld('Name on the door', 'label', { ph: first.name })}<div class="g half">${fld('Size', 'size', { opts: [['1x1', '1 space'], ['2x1', '2 wide'], ['1x2', '2 deep'], ['2x2', '4 spaces'], ['3x1', '3 wide'], ['4x1', '4 wide']] })}${fld('Seats', 'capacity', { type: 'number', min: 0, v: 2, req: true })}</div>${fld('Open it', 'status', { opts: [['active', 'Right away'], ['planned', 'Later'], ['inactive', 'Keep it closed']] })}<p class="err" role="alert"></p>${btn(cell ? 'Add the room' : 'Pick an empty space first', { c: 'pri wide', submit: true, scope: 'organization.write', off: !cell })}</form>`);
    return hd('Change the rooms', 'Click an empty space to add a room. Drag a room to move it.', btn('AI Room & Dept Architect', { c: 'ok', i: 'q', act: 'roomArchitect', scope: 'organization.write' }) + btn('Done', { c: 'pri', go: 'office' })) + two(`<div class="plan" style="grid-template-columns:repeat(${p.grid_cols},1fr);grid-template-rows:repeat(${p.grid_rows},minmax(96px,196px))">${blocks}${cells}</div>`, side);
  }
  acts.roomArchitect = () => {
    const p = plan();
    if (global.FSOrgArchitect) {
      global.FSOrgArchitect.open({
        mode: 'room',
        floorplanId: p ? p.id : null,
        gridX: cell ? cell[0] : null,
        gridY: cell ? cell[1] : null,
        placeRoom: true,
        onApplied: () => { cell = null; redraw(); },
      });
    }
  };
  acts.openArchitect = (arg) => {
    const [mode, deptId] = String(arg || 'department|').split('|');
    if (global.FSOrgArchitect) {
      global.FSOrgArchitect.open({
        mode: mode || 'department',
        departmentId: deptId || undefined,
      });
    }
  };
  const redraw = () => { delete document.getElementById('fs-main').dataset.at; A.draw(false); };
  acts.pickRoom = (id) => { picked = picked === id ? null : id || null; cell = null; redraw(); };
  async function moveRoom(id, at) {
    const [x, y] = at.split(',').map(Number);
    if (!can('organization.write')) throw new Error('This sign-in can look but not change this.');
    await send('PATCH', `floorplans/${enc(plan().id)}/rooms/${enc(id)}`, { grid_x: x, grid_y: y });
    picked = null; delete document.getElementById('fs-main').dataset.at; await changed('Moved.');
  }
  acts.slot = async (at) => { if (picked) { await moveRoom(picked, at); return; } cell = at.split(',').map(Number); redraw(); };
  forms.room = async (v) => {
    const [w, h] = v.size.split('x').map(Number);
    const p = { room_type: v.room_type, grid_x: cell[0], grid_y: cell[1], width: w, height: h, capacity: Number(v.capacity), status: v.status };
    if (v.department_id) p.department_id = v.department_id;
    if (v.label.trim()) p.label = v.label.trim();
    await send('POST', `floorplans/${enc(v.plan)}/rooms`, p); cell = null; delete document.getElementById('fs-main').dataset.at; await changed('The room is ready.');
  };
  document.addEventListener('dragstart', (e) => { const r = e.target.closest && e.target.closest('[data-room]'); if (r) e.dataTransfer.setData('text/plain', r.dataset.room); });
  document.addEventListener('dragover', (e) => { if (e.target.closest && e.target.closest('[data-slot]')) e.preventDefault(); });
  document.addEventListener('drop', (e) => { const c = e.target.closest && e.target.closest('[data-slot]'); if (c) { e.preventDefault(); moveRoom(e.dataTransfer.getData('text/plain'), c.dataset.slot).catch((x) => toast(x.message)); } });

  // ---------------------------------------------------------------- Projects
  const P3 = (on) => {
    const tot = Number((S.d.locks || {}).total_locked_items || 0);
    return seg([['projects', 'Projects'], ['projects/locks', tot ? `Locked (${tot})` : 'Locked items'], ['projects/goals', 'Goals'], ['projects/news', 'News']], on);
  };
  const kindIcon = (p) => (p.domain === 'hardware' ? 'chip' : 'web');
  const kindName = (p) => (p.domain === 'hardware' ? 'Hardware' + (p.platform ? ', ' + String(p.platform).toUpperCase() : '') : 'Software');
  function progress(p) {
    const d = (S.details || {})[p.id] || {};
    const tasks = d.tasks || []; const waiting = (d.dispatches || []).filter((x) => x.status !== 'assigned');
    const queuedInTasks = tasks.filter((t) => t.status === 'queued').length;
    const extraQueued = Math.max(0, (p.open_queue_count || 0) - queuedInTasks);
    return { done: tasks.filter((t) => t.status === 'accepted').length, all: tasks.length + waiting.length + extraQueued };
  }
  function standing(p) {
    if (needs().some((n) => n.project === p.id)) return ['Waiting on you', 'w'];
    if (p.completed) return ['Finished', 'a'];
    if (Number(p.blocker_count || 0) > 0) return [`${p.blocker_count} locked`, 'w'];
    const b = p.blockers || [];
    if (b.includes('company_paused')) return ['Paused', ''];
    if (b.includes('qc_pending')) return ['Being checked', 'a'];
    if (b.includes('skill_gaps')) return ['Learning first', 'w'];
    if (p.open_queue_count || (p.departments || []).length || progress(p).all) return ['Working', 'a'];
    return ['Not started', ''];
  }
  pages.projects = function projectsPage(main, sub, third) {
    if (sub === 'locks') return allLockedItemsPage();
    if (sub === 'goals') return goals();
    if (sub === 'news') return news();
    if (sub === 'new') return newProject();
    if (sub) return third === 'work' ? handOut(sub) : third === 'locks' ? projectLocksPage(sub) : project(sub);
    const ps = projects().slice().sort((a, b) => (standing(b)[1] === 'w') - (standing(a)[1] === 'w'));
    const open = ps.filter((p) => !p.completed).length; const w = ps.filter((p) => standing(p)[1] === 'w').length;
    const found = items('repos', 'candidates').filter((c) => !c.enrolled); const asks = items('cross').filter((x) => x.status === 'pending_acceptance');
    const canStart = can('project.enroll');
    const totalLocks = Number((S.d.locks || {}).total_locked_items || 0);
    return hd(ps.length ? `${plural(open, 'project')} under way` : 'No projects yet', ps.length ? (totalLocks ? `${plural(totalLocks, 'locked item')} across your projects — unlock them in one click or by prompt.` : w ? (w === 1 ? 'One needs attention.' : `${w} need attention.`) : 'Everything is moving smoothly.') : 'Say what you want and the company unlocks every step and gets to work.', P3('projects'))
      + two(col(
        totalLocks ? card(`<div class="fl">${ico('lock', 'w')}<div class="t"><h2>${esc(plural(totalLocks, 'locked item'))} need attention</h2><p class="m s">Correct any locked item directly or let a text prompt fulfill them all.</p></div>${btn('Open locked items', { c: 'pri', go: 'projects/locks' })}</div>`, 'lock-banner') : '',
        ps.length ? list(...ps.map((p) => { const g = progress(p); const s = standing(p); return row(ico(kindIcon(p)), projName(p.id), p.brief, pill(s[0], s[1]), { go: 'projects/' + enc(p.id), c: 'tall', under: g.all ? `<div class="fl prog">${bar(g.done / g.all * 100)}<span class="m s">${g.done} of ${g.all} done</span></div>` : '<div class="m s">No work handed out yet</div>' }); })) : empty('Nothing here yet', 'Describe what you want on the right to start immediately with all setup unlocked.'),
        found.length ? sec('Found on this computer') + list(...found.map((c) => row(ico('box'), projName(c.id), 'A project folder that isn’t in the company yet', btn('Bring it in', { c: 'ok', act: 'bringIn', arg: c.id, scope: 'project.enroll' })))) : ''),
      col(card(`<form data-form="plan" class="col"><h2>Start or unlock a job by prompt</h2><p class="m s">Type what you want done. Automatically fulfills locked items (staffing, permissions, training, hardware skills, dispatches, and independent QC).</p>${fld('Target job', 'target_project', { opts: [['', 'Create a new project']].concat(ps.filter((p) => !p.completed).map((p) => [p.id, `Unlock & finish: ${projName(p.id)}${p.locked_count ? ` (${p.locked_count} locked)` : ''}`])) })}${fld('What do you want done?', 'goal', { lines: 3, ph: 'A birdhouse camera that texts me — or: Fulfill all locked items and finish this job', req: true })}${fld('Kind (for new projects)', 'domain', { opts: [['auto', 'Auto-detect from prompt'], ['software', 'Software'], ['hardware', 'Something you hold (Hardware)']] })}<label class="fl s"><input type="checkbox" name="fulfill_locks" value="1" checked/><span>Fulfill all locked items automatically</span></label><p class="err" role="alert"></p>${btn('Run prompt & fulfill locks', { c: 'pri wide', submit: true, off: !canStart })}</form>${btn('Guided 5-step wizard', { c: 'ok wide', i: 'plus', act: 'wizard', scope: 'project.enroll' })}${btn('Set it up myself', { c: 'wide', go: 'projects/new' })}`),
        card(`<h2>Repositories</h2><p class="m s">Attach local folders or GitHub repos and review department branches.</p>${btn('Open repositories', { c: 'wide', i: 'box', go: 'settings/advanced/repos' })}`),
        card(`<h2>Between departments</h2>${asks.length ? asks.map((x) => row('', `${deptName(x.requesting_department_id)}: ${x.subject}`, `From ${deptName(x.delivering_department_id)}${x.project_id ? ', for ' + projName(x.project_id) : ''}`, '', { c: 'c' }) + btn('Accept for ' + deptName(x.delivering_department_id), { c: 'ok wide', act: 'accept', arg: x.id, scope: 'organization.write' })).join('') : '<p class="m s">Nobody is asking another department for anything.</p>'}<div class="kv">${link('Ask one department to help another', { act: 'crossAsk', scope: 'organization.write' })}</div>`)));
  };
  acts.wizard = () => { if (global.__projectWizard && global.__projectWizard.open) global.__projectWizard.open(); else go('projects/new'); };
  forms.plan = async (v, f) => {
    const b = f.querySelector('[type=submit]');
    b.textContent = 'Working & unlocking…';
    try {
      const target = String(v.target_project || '').trim();
      const fulfillAll = Boolean(v.fulfill_locks);
      let r;
      if (target || fulfillAll || !(S.d.conn || {}).connected) {
        const payload = {
          prompt: v.goal.trim(),
          project_id: target || undefined,
          domain: v.domain && v.domain !== 'auto' ? v.domain : undefined,
          platform: 'esp32',
          auto_resume: false,
          auto_accept: false,
          use_live_model: true,
        };
        r = await send('POST', target ? `projects/${enc(target)}/fulfill-prompt` : 'projects/fulfill-prompt', payload);
      } else {
        r = await send('POST', 'company/auto-generate-workflow', { goal: v.goal.trim(), domain: v.domain === 'hardware' ? 'hardware' : 'software', platform: 'esp32', use_live_model: true, fulfill_locks: true });
      }
      f.classList.remove('dirty');
      await changed(r.detail || 'Done — locked items fulfilled.');
      if (r.project_id) go('projects/' + enc(r.project_id));
    } finally {
      if (b) b.textContent = 'Run prompt & fulfill locks';
    }
  };

  function renderLockCard(pid, lock) {
    const fields = (lock.editable_fields || []).map((ef) => {
      if (ef.type === 'employee_optional') {
        return fld(ef.label, `p:${ef.name}`, { opts: [['', 'Auto-hire best head']].concat(peopleOpts()), v: ef.default || '' });
      }
      if (ef.type === 'select') {
        return fld(ef.label, `p:${ef.name}`, { opts: ef.options || [], v: ef.default || '' });
      }
      return fld(ef.label, `p:${ef.name}`, {
        type: ef.type === 'number' ? 'number' : ef.type === 'url' ? 'url' : 'text',
        step: ef.type === 'number' ? '0.01' : undefined,
        min: ef.type === 'number' ? 0 : undefined,
        v: ef.default == null ? '' : String(ef.default),
      });
    }).join('');
    return `<div class="card lock-card ${lock.severity === 'blocker' ? 'is-blocker' : ''}">
      <div class="fl top-a">
        ${ico(lock.severity === 'blocker' ? 'lock' : 'check', lock.severity === 'blocker' ? 'w' : 'a')}
        <div class="t">
          <div class="sb"><h3>${esc(lock.title)}</h3>${pill(lock.severity === 'blocker' ? 'Locked' : 'Ready for OK', lock.severity === 'blocker' ? 'w' : 'a')}</div>
          <p class="m s">${esc(lock.reason)}</p>
        </div>
      </div>
      <form data-form="fixLock" class="lock-form">
        <input type="hidden" name="project_id" value="${esc(pid)}"/>
        <input type="hidden" name="lock_id" value="${esc(lock.id)}"/>
        <input type="hidden" name="fix_action" value="${esc(lock.fix_action)}"/>
        ${fields ? `<div class="lock-fields">${fields}</div>` : ''}
        <p class="err" role="alert"></p>
        <div class="fl end">${btn(lock.fix_label || 'Fix this item', { c: lock.severity === 'blocker' ? 'pri' : 'ok', submit: true, scope: 'project.enroll' })}</div>
      </form>
    </div>`;
  }

  function projectLocksPage(id) {
    const p = projects().find((x) => x.id === id);
    const d = (S.details || {})[id];
    if (!p) return hd('That project isn’t here', '', btn('See all projects', { c: 'pri', go: 'projects' }), ['projects', 'Projects']);
    const locks = (d && d.locks) || (((S.d.locks || {}).projects || []).find((x) => x.project_id === id) || {}).locks || [];
    const promptCard = card(`<form data-form="jobPrompt" class="lock-prompt-box">
      <input type="hidden" name="project_id" value="${esc(id)}"/>
      <h2>Fulfill all locked items with a text prompt</h2>
      <p class="m s">Describe any adjustments or simply click Run to fulfill every locked item (policy rules, dormant departments, vacant heads, overdue training, hardware skills, waiting dispatches, queued tasks, and independent QC).</p>
      ${fld('Prompt / instructions', 'prompt', { lines: 2, v: 'Fulfill all locked items and finish this job' })}
      <div class="fl wrap">
        <label class="fl s"><input type="checkbox" name="auto_resume" value="1" ${A.isPaused() ? '' : 'disabled'}/><span>Resume company if paused</span></label>
        <label class="fl s"><input type="checkbox" name="auto_accept" value="1"/><span>Accept QC-passed deliverable automatically</span></label>
      </div>
      <p class="err" role="alert"></p>
      <div class="fl wrap">
        ${btn('Run prompt & fulfill all locks', { c: 'pri', i: 'unlock', submit: true, scope: 'project.enroll' })}
        ${btn('Back to project', { go: 'projects/' + enc(id) })}
      </div>
    </form>`);
    return hd(`Locked items · ${projName(id)}`, locks.length ? `${plural(locks.length, 'item')} need attention. Correct any item right below or fulfill them all at once.` : 'Nothing is locked on this job!', btn('Back to project', { go: 'projects/' + enc(id) }), ['projects/' + enc(id), projName(id)])
      + two(
        col(locks.length ? locks.map((l) => renderLockCard(id, l)).join('') : empty('All clear!', 'There are no locked items left on this job.', btn('Go back to the project', { c: 'pri', go: 'projects/' + enc(id) }))),
        col(promptCard, card(`<h2>Project summary</h2>${kv('Status', p.completed ? 'Completed' : (locks.length ? plural(locks.length, 'locked item') : 'Moving'))}${kv('Brief', p.brief || '—')}`))
      );
  }

  function allLockedItemsPage() {
    const lk = S.d.locks || { total_locked_items: 0, projects: [] };
    const groups = lk.projects || [];
    return hd(lk.total_locked_items ? `${plural(lk.total_locked_items, 'locked item')} across ${plural(groups.length, 'job')}` : 'Nothing is locked!',
      lk.total_locked_items ? 'Correct any locked item directly on this page, or run a prompt to fulfill every lock on a job at once.' : 'Every job is clear and ready to move.',
      P3('projects/locks'))
      + (groups.length
        ? col(...groups.map((g) => `<div class="col">
            <div class="sb sec">
              <h2>${esc(projName(g.project_id))} <span class="m s">(${esc(plural(g.locked_count, 'locked item'))})</span></h2>
              <div class="fl">
                ${btn('Fulfill all on this job', { c: 'pri', i: 'unlock', act: 'fulfillAllOnJob', arg: g.project_id, scope: 'project.enroll' })}
                ${btn('Open job locks', { go: `projects/${enc(g.project_id)}/locks` })}
              </div>
            </div>
            ${(g.locks || []).map((l) => renderLockCard(g.project_id, l)).join('')}
          </div>`))
        : empty('Zero locked items', 'All your projects are unlocked. Start a new one anytime.', btn('Go to Projects', { c: 'pri', go: 'projects' })));
  }

  forms.fixLock = async (v, f) => {
    const b = f.querySelector('[type=submit]');
    const orig = b ? b.textContent : '';
    if (b) b.textContent = 'Fixing…';
    try {
      const params = {};
      Object.keys(v).filter((k) => k.startsWith('p:')).forEach((k) => { params[k.slice(2)] = v[k]; });
      const r = await send('POST', `projects/${enc(v.project_id)}/locks/fix`, {
        lock_id: v.lock_id,
        fix_action: v.fix_action,
        params,
      });
      f.classList.remove('dirty');
      await changed(r.detail || 'Fixed.');
    } finally {
      if (b) b.textContent = orig;
    }
  };
  forms.jobPrompt = async (v, f) => {
    const b = f.querySelector('[type=submit]');
    const orig = b ? b.textContent : '';
    if (b) b.textContent = 'Fulfilling all locked items…';
    try {
      const r = await send('POST', `projects/${enc(v.project_id)}/fulfill-prompt`, {
        prompt: String(v.prompt || '').trim(),
        auto_resume: Boolean(v.auto_resume),
        auto_accept: Boolean(v.auto_accept),
        use_live_model: true,
      });
      f.classList.remove('dirty');
      await changed(r.detail || 'All locked items fulfilled.');
    } finally {
      if (b) b.textContent = orig;
    }
  };
  acts.fulfillAllOnJob = async (pid) => {
    const r = await send('POST', `projects/${enc(pid)}/fulfill-prompt`, {
      prompt: 'Fulfill all locked items and finish queued work',
      auto_resume: false,
      auto_accept: false,
      use_live_model: true,
    });
    await changed(r.detail || 'All locked items fulfilled.');
  };
  acts.bringIn = async (id) => { const c = items('repos', 'candidates').find((x) => x.id === id); await send('POST', 'projects', { id, brief: c.remote_url || ('Local repo ' + c.path) }); await changed(projName(id) + ' is in the company.'); };
  acts.accept = async (id) => { await send('POST', `cross-department-requests/${enc(id)}/accept`, {}); await changed('Accepted.'); };
  const monthOut = () => new Date(Date.now() + 14 * 864e5).toISOString().slice(0, 10);
  acts.crossAsk = () => dialog(`${dlgHead('Ask one department to help another')}<form data-form="cross">${fld('Project', 'project_id', { opts: projOpts() })}<div class="g half">${fld('Who needs it', 'requesting_department_id', { opts: deptOpts() })}${fld('Who does it', 'delivering_department_id', { opts: deptOpts(), v: (depts()[1] || {}).id })}</div>${fld('What do they need?', 'subject', { req: true })}${fld('Details', 'brief', { lines: 2, req: true })}${fld('How do you know it’s done?', 'acceptance_criteria', { req: true })}<div class="g half">${fld('At most, in practice money', 'budget', { type: 'number', min: 0, step: '0.01', v: '1.00', pre: '$', req: true })}${fld('By', 'due', { type: 'date', v: monthOut(), req: true })}</div>${dlgFoot('Send the request')}</form>`);
  forms.cross = async (v) => { const head = dept(v.requesting_department_id); await send('POST', 'cross-department-requests', { project_id: v.project_id, requesting_department_id: v.requesting_department_id, delivering_department_id: v.delivering_department_id, subject: v.subject.trim(), brief: v.brief.trim(), acceptance_criteria: v.acceptance_criteria.trim(), budget_owner: (head && head.seat && head.seat.principal_id) || v.requesting_department_id, budget_cents: Math.round(Number(v.budget) * 100), due_at: new Date(v.due + 'T17:00').toISOString(), escalation_path: 'ceo' }); closeDialog(); await changed('Request sent.'); };

  function project(id) {
    const p = projects().find((x) => x.id === id); const d = (S.details || {})[id];
    if (!p) return hd('That project isn’t here', 'It may have been renamed.', btn('See all projects', { c: 'pri', go: 'projects' }), ['projects', 'Projects']);
    if (!d) return hd(projName(id), p.brief, btn('Try again', { act: 'reload' }), ['projects', 'Projects']);
    const q = openQuestions().find((x) => x.project_id === id);
    const tasks = d.tasks || []; const open = tasks.filter((t) => t.status !== 'accepted'); const done = tasks.filter((t) => t.status === 'accepted');
    const wait = (d.dispatches || []).filter((x) => x.status !== 'assigned'); const g = progress(p);
    const passed = new Set((d.qc_inspections || []).filter((x) => x.verdict === 'pass').map((x) => x.task_id));
    const sum = (l) => l.reduce((n, t) => n + Number(t.cost != null ? t.cost : t.cost_cents || 0), 0);
    const mine = (t) => { const e = person(t.actor); return e ? face(e) : ico('people'); };
    const by = (t) => { const e = person(t.actor); return e ? `${e.display_name}, ${deptName(personDept(e))}` : who(t.actor); };
    const act = (t) => (t.status === 'queued' ? btn('Start', { c: 'ok', act: 'startTask', arg: t.id, scope: 'task.dispatch' }) : t.artifact_hash ? btn(passed.has(t.id) ? 'Accept it' : 'Check it', { c: 'ok', act: 'checkTask', arg: id + '|' + t.id }) : taskPill(t.status));
    const waitAct = (x) => (x.status === 'blocked_vacant_head'
      ? btn('Seat head', { c: 'ok', act: 'quickFixLock', arg: `${id}|lock-vacant-head-${x.department_id}|staff_department_head|${x.department_id}`, scope: 'project.enroll' })
      : x.status === 'queued_for_head'
        ? btn('Assign & queue', { c: 'ok', act: 'quickFixLock', arg: `${id}|lock-dispatch-${x.id}|assign_dispatch|${x.id}`, scope: 'project.enroll' })
        : taskPill(x.status));
    const work = open.map((t) => row(mine(t), taskName(t), by(t), num(usd(t.cost != null ? t.cost : t.cost_cents)) + act(t)))
      .concat(wait.map((x) => row(ico('people', x.status === 'blocked_vacant_head' ? 'w' : ''), deptName(x.department_id), x.brief, waitAct(x))));
    if (done.length) work.push(row(ico('check', 'a'), plural(done.length, 'finished piece'), done.slice(-3).map(taskName).join(', '), '', { act: 'finished', arg: id }));
    const gaps = d.skill_gaps || []; const queuedCount = open.filter((t) => t.status === 'queued').length;
    const repoAssigns = d.repository_assignments || [];
    const locks = d.locks || [];
    const lockBanner = locks.length ? card(`<div class="fl top-a">${ico('lock', 'w')}<div class="t"><h2>${esc(plural(locks.length, 'locked item'))} holding up this job</h2><p class="m s">${esc(locks.slice(0, 3).map((l) => l.title).join(' · '))}</p><div class="fl wrap gap">${btn('Fix all locked items', { c: 'pri', i: 'unlock', act: 'fulfillAllOnJob', arg: id, scope: 'project.enroll' })}${btn(`Correct locked items (${locks.length})`, { c: 'ok', go: `projects/${enc(id)}/locks` })}</div></div></div>`, 'lock-banner') : '';
    const promptCard = card(`<form data-form="jobPrompt" class="lock-prompt-box"><input type="hidden" name="project_id" value="${esc(id)}"/><h2>Job prompt</h2><p class="m s">Give an instruction or tell the company to fulfill all locked items on this job.</p>${fld('Instruction', 'prompt', { lines: 2, ph: 'Fulfill all locked items, run QC, and prepare deliverables' })}<p class="err" role="alert"></p>${btn('Run prompt & unlock all', { c: 'pri wide', i: 'unlock', submit: true, scope: 'project.enroll' })}</form>`);
    return hd(projName(id), p.brief, (locks.length ? btn(`Locked items (${locks.length})`, { c: 'ok', i: 'lock', go: `projects/${enc(id)}/locks` }) : '') + (queuedCount ? btn(`Run ${queuedCount} queued`, { c: 'ok', act: 'runQueued', arg: id, scope: 'task.dispatch' }) : '') + btn('Hand out work', { i: 'plus', go: `projects/${enc(id)}/work`, scope: 'project.enroll' }), ['projects', 'Projects'])
      + two(col(lockBanner, q ? `<div class="card ask"><div class="fl"><span class="w">${ic('q')}</span><div class="t"><h2>${esc(deptName(q.department_id))} is waiting on you</h2><p class="m s">${esc(q.subject)}</p></div>${btn('Answer', { c: 'pri', go: 'today/question/' + enc(q.id) })}</div></div>` : '',
        sec('The work', g.all ? `${g.done} of ${g.all} done` : ''), work.length ? list(...work) : empty('No work yet', 'Use the Job prompt on the right or hand work out directly.', btn('Hand out work', { c: 'ok', go: `projects/${enc(id)}/work`, scope: 'project.enroll' })),
        (d.timeline || []).length ? sec('Lately') + card(d.timeline.slice(0, 5).map((e) => kvh(eventWords(e), `<span class="m s">${esc(clock(e.at))}</span>`)).join('')) : ''),
      col(promptCard, card(`<h2>Practice money</h2><div class="big">${esc(usd(sum(tasks)))}</div><div class="m s">on work so far. Never charged</div>${kv('Handed to departments', usd((d.dispatches || []).reduce((n, x) => n + x.budget_cents, 0)), 'n')}`),
        card(`<h2>Can we build it?</h2>${gaps.length ? `<p class="m s">Skills still to learn</p>${gaps.map((x) => kvh(words(typeof x === 'string' ? x : x.skill_id || x.name), '<span class="w">Not ready</span>')).join('')}` : `<p class="fl a">${ic('check', 18)}The skills are ready</p>`}<div class="kv">${link('See & fix skills', { act: 'skills', arg: id })}</div>`),
        card(`<h2>Details</h2>${kv('Kind', kindName(p))}${kv('Who can see it', { public: 'Anyone', internal: 'Company only', restricted: 'Only who you name' }[p.classification] || words(p.classification))}${p.enrolled_at ? kv('Started', day(p.enrolled_at)) : ''}${kv('GitHub', d.github ? 'Connected' : 'Not connected')}${repoAssigns.length ? kv('Repositories', plural(repoAssigns.length, 'attached repo')) : ''}<div class="kv">${link('Repositories', { go: 'settings/advanced/repos' })}</div><div class="kv">${link('Open the detailed view', { act: 'projectTools', arg: id })}</div>`)));
  }
  const EV = { 'task.queued': 'Work added', 'task.produced': 'Work finished, ready to check', 'project.accepted': 'You accepted a piece', 'project.enrolled': 'Project started', 'project.lock_fixed': 'Locked item fixed', 'project.locks_fulfilled': 'Job locks fulfilled', 'owner.request_responded': 'You answered a question', 'employee.interaction': 'You talked with someone', 'policy.proposed': 'Someone asked for a rule change', 'policy.approved': 'A rule changed' };
  function eventWords(e) { return EV[e.kind] || words(String(e.kind || '').replace(/\./g, ' ')); }
  acts.quickFixLock = async (arg) => {
    const [pid, lockId, fixAction, ref] = arg.split('|');
    const params = fixAction === 'staff_department_head' ? { department_id: ref } : fixAction === 'assign_dispatch' ? { dispatch_id: ref } : {};
    const r = await send('POST', `projects/${enc(pid)}/locks/fix`, { lock_id: lockId, fix_action: fixAction, params });
    await changed(r.detail || 'Fixed.');
  };
  acts.projectTools = (id) => { go('settings/advanced/projects'); setTimeout(() => { const i = projects().findIndex((p) => p.id === id); const b = document.querySelectorAll('#project-list .desk-item-actions')[i]; if (b) b.querySelector('button').click(); }, 400); };
  acts.startTask = async (id) => { await send('POST', `tasks/${enc(id)}/dispatch-worker`, {}); await changed('Started.'); };
  acts.runQueued = async (id) => { const r = await send('POST', `projects/${enc(id)}/run-queued`, {}); await changed(`Ran ${plural((r && r.executed_count) || (r && r.executed && r.executed.length) || 0, 'queued task')}.`); };
  acts.finished = (id) => { const l = ((S.details[id] || {}).tasks || []).filter((t) => t.status === 'accepted'); dialog(`${dlgHead('Finished pieces', 'All accepted by you.')}${l.map((t) => row(ico('check', 'a'), taskName(t), who(t.actor), num(usd(t.cost)), { c: 'c' }) + (t.deliverable_text ? `<details><summary>Read deliverable</summary><pre class="raw">${esc(t.deliverable_text)}</pre></details>` : '')).join('')}<div class="fl end">${btn('Close', { act: 'close' })}</div>`, { wide: true }); };
  acts.checkTask = (arg) => {
    const [pid, id] = arg.split('|'); const d = S.details[pid]; const t = d.tasks.find((x) => x.id === id);
    const qc = (d.qc_inspections || []).filter((x) => x.task_id === id); const pass = t.qc_verdict === 'pass' || qc.some((x) => x.verdict === 'pass' && x.artifact_hash === t.artifact_hash);
    dialog(`${dlgHead(taskName(t), 'Made by ' + who(t.actor) + '.')}${kv('Quality', pass ? 'Passed' : (t.qc_verdict || (qc.length ? 'Sent back' : 'Not checked yet')))}${kv('Practice money', usd(t.cost), 'n')}${kv('Record', String(t.artifact_hash).slice(0, 12))}${t.deliverable_text ? `<div class="gap"><span class="lb">Deliverable</span><pre class="raw">${esc(t.deliverable_text)}</pre></div>` : ''}<p class="err" role="alert"></p><div class="fl end wrap">${btn('Close', { act: 'close' })}${pass ? '' : btn('Run independent QC check', { c: 'ok', act: 'requestQc', arg, scope: 'project.enroll' })}${btn('Accept it', { c: 'pri', act: 'acceptTask', arg, scope: 'artifact.accept', off: !pass })}</div>${pass ? '' : '<p class="m s">Independent Quality Control checks the exact artifact, then you can accept it.</p>'}`, { wide: Boolean(t.deliverable_text) });
  };
  const hash = (pid, id) => S.details[pid].tasks.find((x) => x.id === id).artifact_hash;
  acts.requestQc = async (arg) => { const [pid, id] = arg.split('|'); const r = await send('POST', `tasks/${enc(id)}/request-qc`, {}); await changed(`QC (${r.inspector || 'Quality Control'}): ${r.verdict || 'checked'}.`); acts.checkTask(pid + '|' + id); };
  acts.qc = async (arg) => { const [pid, id, verdict] = arg.split('|'); await send('POST', `tasks/${enc(id)}/quality-inspect`, { artifact_hash: hash(pid, id), verdict }); await changed(verdict === 'pass' ? 'Passed.' : 'Sent back.'); acts.checkTask(pid + '|' + id); };
  acts.acceptTask = async (arg) => { const [pid, id] = arg.split('|'); await send('POST', `tasks/${enc(id)}/accept`, { artifact_hash: hash(pid, id) }); closeDialog(); await changed('Accepted.'); };
  acts.skills = async (id) => {
    const s = await get(`projects/${enc(id)}/skills`); const l = s.learning || [];
    const doneOf = (x) => x.status === 'acquired' || x.status === 'certified';
    dialog(`${dlgHead('Skills this project needs', (s.gaps || []).length ? 'Work that needs a missing skill waits until it’s learned and certified.' : 'Everything is ready.')}${l.length ? l.map((x) => { const k = x.id || x.assignment_id; return row(ico(doneOf(x) ? 'check' : 'idea', doneOf(x) ? 'a' : 'w'), words(x.skill_id || x.skill), doneOf(x) ? 'Ready' : `${who(x.learner || x.assignee || x.department_id)} is learning it`, doneOf(x) ? '' : btn('Give a page to read', { act: 'study', arg: `${id}|${k}`, scope: 'organization.write' }) + btn('Study & certify', { c: 'ok', act: 'certify', arg: `${id}|${k}`, scope: 'organization.write' })); }).join('') : '<p class="m s">No special skills are listed for this project.</p>'}<p class="err" role="alert"></p><div class="fl end">${btn('Close', { act: 'close' })}</div>`, { wide: true });
  };
  acts.study = (arg) => { const [id, k] = arg.split('|'); const el = dialog(`${dlgHead('Study & certify from a reference page', 'Provide an approved documentation URL or short study note.')}<form data-form="study"><input type="hidden" name="k" value="${esc(k)}"/><input type="hidden" name="id" value="${esc(id)}"/>${fld('Web address (optional)', 'url', { type: 'url', ph: 'https://docs.espressif.com/...' })}${fld('Study notes', 'summary', { lines: 2, v: 'Reviewed official documentation and board specifications.' })}${dlgFoot('Study & certify')}</form>`); return el; };
  forms.study = async (v) => { await send('POST', `learning/${enc(v.k)}/complete-and-certify`, { url: (v.url || '').trim(), study_summary: (v.summary || '').trim() }); closeDialog(); await changed('Studied and certified.'); };
  acts.certify = async (arg) => { const [id, k] = arg.split('|'); await send('POST', `learning/${enc(k)}/complete-and-certify`, {}); await changed('Studied and certified.'); await acts.skills(id); };

  const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 48);
  const pickRow = (d) => `<div class="kv pickd"><label class="fl"><input type="checkbox" name="d:${esc(d.id)}" ${d.on ? 'checked' : ''}/><b>${esc(d.name)}</b></label><span class="money"><span>$</span><input name="b:${esc(d.id)}" type="number" min="0" step="0.01" aria-label="Limit for ${esc(d.name)}" value="${(d.cents / 100).toFixed(2)}"/></span></div>`;
  const pickRows = (rows) => { const on = rows.filter((d) => d.on); const top = on.length ? on : rows; const rest = on.length ? rows.filter((d) => !d.on) : []; return top.map(pickRow).join('') + (rest.length ? `<details><summary>Add another department</summary>${rest.map(pickRow).join('')}</details>` : '') + PICK_SUM; };
  const PICK_SUM = '<div class="kv"><span>At most, in practice money</span><span class="n" data-sum></span></div>';
  const budgets = (v) => { const o = {}; Object.keys(v).filter((k) => k.startsWith('d:')).forEach((k) => { const id = k.slice(2); o[id] = Math.round(Number(v['b:' + id] || 0) * 100); }); return o; };
  function sumUp(f) { const el = f.querySelector('[data-sum]'); if (el) el.textContent = usd(Object.values(budgets(Object.fromEntries(new FormData(f).entries()))).reduce((a, b) => a + b, 0)); }
  document.addEventListener('input', (e) => { const f = e.target.closest && e.target.closest('form.sums'); if (f) sumUp(f); });
  const START = { engineering: 500, quality: 300, art: 100 };
  function newProject() {
    const rows = depts().filter(isOpen).filter((d) => d.id !== 'executive').map((d) => ({ id: d.id, name: d.name, on: d.id in START, cents: START[d.id] || 0 })).sort((a, b) => b.on - a.on);
    return hd('New project', 'Three questions. You can change any of it later.', btn('Use guided 5-step wizard', { c: 'ok', act: 'wizard', scope: 'project.enroll' }), ['projects', 'Projects'])
      + `<form data-form="newProject" class="sums">${two(card(`<div class="col">${fld('What should it do?', 'brief', { lines: 3, req: true, ph: 'A birdhouse camera that texts me a photo when a bird lands' })}<fieldset><legend class="lb">What kind of thing is it?</legend><div class="g half"><label class="pick"><input type="radio" name="domain" value="hardware"/><span><b>Something you hold</b><span class="m s">Electronics, on an ESP32 board</span></span></label><label class="pick"><input type="radio" name="domain" value="software" checked/><span><b>Software</b><span class="m s">A website or an app</span></span></label></div></fieldset>${fld('How do you know it’s done?', 'done', { lines: 2, ph: 'It texts one clear photo within a minute' })}<div class="g half">${fld('Name', 'name', { req: true, ph: 'Birdhouse Camera' })}${fld('Who can see it', 'classification', { opts: [['internal', 'Company only'], ['public', 'Anyone'], ['restricted', 'Only who you name']] })}</div></div>`),
        col(card(`<h2>Who works on it</h2><p class="m s">${rows.length ? 'A usual team. Change it if you like. Each has its own limit.' : 'No department is open yet. Hire someone to run one first.'}</p>${rows.length ? pickRows(rows) : ''}`), '<p class="err" role="alert"></p>', btn('Start the project', { c: 'pri wide', submit: true, scope: 'project.enroll', off: !rows.length }), btn('Save it for later', { c: 'pl wide', act: 'saveLater', scope: 'project.enroll' })))}</form>`;
  }
  pages.projects.after = (main) => { const f = main.querySelector('form.sums'); if (f) sumUp(f); };
  async function enroll(v) {
    if (!v.brief.trim() || !v.name.trim()) throw new Error('Say what it should do and give it a name.');
    const id = slug(v.name);
    if (!id) throw new Error('The name needs at least one letter or number.');
    if (projects().some((p) => p.id === id)) throw new Error('There’s already a project with that name.');
    const p = { id, brief: v.brief.trim(), classification: v.classification };
    if (v.domain === 'hardware') { p.domain = 'hardware'; p.platform = 'esp32'; }
    await send('POST', 'projects', p);
    return id;
  }
  acts.saveLater = async (_, el) => { const f = el.closest('form'); const id = await enroll(Object.fromEntries(new FormData(f).entries())); f.classList.remove('dirty'); await changed('Saved. Nothing has started.'); go('projects/' + enc(id)); };
  forms.newProject = async (v, f) => {
    const b = budgets(v);
    if (!Object.keys(b).length) throw new Error('Pick at least one department, or save it for later.');
    if (!v.done.trim()) throw new Error('Say how you’ll know it’s done, so Quality can check it.');
    const id = await enroll(v); f.classList.remove('dirty');
    let note = 'The project has started.';
    try { await send('POST', `projects/${enc(id)}/dispatch-brief`, { brief: v.brief.trim(), acceptance_criteria: v.done.trim(), department_budgets: b }); } catch (e) { note = 'The project is saved, but the work wasn’t handed out: ' + e.message; }
    await changed(note); go('projects/' + enc(id));
  };
  function handOut(id) {
    const p = projects().find((x) => x.id === id) || { id }; const o = S.cache['opt:' + id];
    if (!o) {
      get(`projects/${enc(id)}/dispatch-options`).then((r) => { S.cache['opt:' + id] = r; if (S.route[1] === id) redraw(); }).catch((e) => { S.cache['opt:' + id] = { error: e.message }; if (S.route[1] === id) redraw(); });
      return hd('Hand out work', projName(id), '', ['projects/' + enc(id), projName(id)]);
    }
    if (o.error) return hd('Hand out work', o.error, '', ['projects/' + enc(id), projName(id)]);
    const rec = S.cache['rec:' + id]; const pick = new Map(((rec || {}).departments || []).map((d) => [d.id, d]));
    const rows = (o.departments || []).filter((d) => d.dispatchable).map((d) => ({ id: d.id, name: d.name, on: pick.has(d.id), cents: pick.has(d.id) ? Number(pick.get(d.id).budget_cents || 0) : 300 }));
    const f = o.fields || {}; const tpl = (k) => ((f[k] || {}).templates || []);
    return hd('Hand out work', `For ${projName(id)}. Each department’s head decides who does it.`, '', ['projects/' + enc(id), projName(id)])
      + `<form data-form="handOut" class="sums"><input type="hidden" name="id" value="${esc(id)}"/>${two(col(card(`<div class="col">${fld('What needs doing?', 'brief', { lines: 4, req: true, v: (rec && rec.brief) || o.brief_default || p.brief })}<div class="fl wrap">${tpl('brief').map((t) => `<button type="button" class="tog" data-act="fillIn" data-arg="brief|${esc(t.body)}">${esc(t.label)}</button>`).join('')}</div>${fld('How do you know it’s done?', 'done', { lines: 3, req: true, v: (rec && rec.acceptance_criteria) || '' })}<div class="fl wrap">${tpl('acceptance_criteria').map((t) => `<button type="button" class="tog" data-act="fillIn" data-arg="done|${esc(t.body)}">${esc(t.label)}</button>`).join('')}</div>${fld('Finish by (optional)', 'due', { type: 'date' })}</div>`),
        card(`<div class="fl"><div class="t"><h2>One small job instead?</h2><p class="m s">Add a single piece of work to the line.</p></div>${btn('Add one job', { act: 'oneJob', arg: id, scope: 'task.create' })}</div>`)),
      col(card(`<div class="sb"><h2>Who does it</h2>${link('Pick for me', { act: 'recommend', arg: id, scope: 'project.enroll' })}</div>${rec ? `<p class="m s">Picked for you. Change it if you like.</p>` : ''}${rows.length ? pickRows(rows) : '<p class="m s">No department can take work yet. Give one a head first.</p>'}`), '<p class="err" role="alert"></p>', btn('Hand it out', { c: 'pri wide', submit: true, scope: 'project.enroll', off: !rows.length })))}</form>`;
  }
  acts.fillIn = (arg, el) => { const i = arg.indexOf('|'); const t = el.closest('form').querySelector(`[name=${arg.slice(0, i)}]`); t.value = arg.slice(i + 1); el.closest('form').classList.add('dirty'); };
  acts.recommend = async (id, el) => { el.textContent = 'Thinking'; S.cache['rec:' + id] = await send('POST', `projects/${enc(id)}/dispatch-recommend`, { use_live: true }); redraw(); };
  forms.handOut = async (v, f) => { const b = budgets(v); if (!Object.keys(b).length) throw new Error('Pick at least one department.'); const p = { brief: v.brief.trim(), acceptance_criteria: v.done.trim(), department_budgets: b }; if (v.due) p.due_at = new Date(v.due + 'T17:00').toISOString(); await send('POST', `projects/${enc(v.id)}/dispatch-brief`, p); f.classList.remove('dirty'); delete S.cache['rec:' + v.id]; delete S.cache['opt:' + v.id]; await changed('Handed out.'); go('projects/' + enc(v.id)); };
  acts.oneJob = (id) => dialog(`${dlgHead('Add one job', 'It waits in line until you start it.')}<form data-form="oneJob"><input type="hidden" name="id" value="${esc(id)}"/>${fld('Name', 'name', { req: true, ph: 'Wiring guide' })}${fld('Kind of work', 'action', { opts: [['draft', 'Write or make something'], ['review', 'Check something'], ['prepare_pr', 'Prepare code for GitHub']] })}${fld('At most, in practice money', 'cost', { type: 'number', min: 0, step: '0.01', v: '1.00', pre: '$', req: true })}${dlgFoot('Add the job')}</form>`);
  forms.oneJob = async (v) => { await send('POST', `projects/${enc(v.id)}/tasks`, { task_id: slug(v.name) || 'task-' + Date.now(), action: v.action, cost: Math.round(Number(v.cost) * 100) }); closeDialog(); await changed('Added to the line.'); go('projects/' + enc(v.id)); };

  const metric = () => (S.d.scorecard || {}).metrics || {};
  function goals() {
    const m = metric(); const open = items('objectives').filter((x) => x.status === 'open'); const closed = items('objectives').filter((x) => x.status === 'closed');
    const rate = m.qc_pass_rate; const om = (S.d.metrics && S.d.metrics.overall) || null;
    const scoreVal = (v) => (v == null || !Number.isFinite(Number(v)) ? 'Baseline' : Math.round(Number(v)) + '/100');
    const goal = (x) => { const want = x.target && Number(x.target.accepted_artifacts); const have = Number(m.accepted_artifacts || 0); return row(ico('flag'), x.title, `By ${day(x.due_at)}${want ? '' : '. No target set'}`, btn('Mark done', { c: 'ok', act: 'goalDone', arg: x.id, scope: 'organization.write' }), { c: want ? 'tall' : '', under: want ? `<div class="fl prog">${bar(have / want * 100)}<span class="m s">${have} of ${want} pieces</span></div>` : '' }); };
    return hd(`${plural(m.accepted_artifacts || 0, 'piece')} of work accepted`, rate == null ? 'Quality hasn’t checked anything yet.' : `${Math.round(rate * 100)}% of checks pass.`, P3('projects/goals'))
      + two(col(sec('Your goals'), open.length ? list(...open.map(goal)) : empty('No goals yet', 'A goal gives the company something to aim for.'), `<div>${btn('Add a goal', { i: 'plus', act: 'goal', scope: 'organization.write' })}</div>`, closed.length ? sec('Done') + list(...closed.map((x) => row(ico('check', 'a'), x.title, 'Done ' + day(x.closed_at), '', { c: 'c' }))) : ''),
        col(card(`<h2>How the company is doing</h2>${kv('Accepted', m.accepted_artifacts || 0, 'n')}${kv('Checks that pass', rate == null ? 'None yet' : Math.round(rate * 100) + '%', 'n')}${m.overdue_dispatches == null ? '' : kv('Late', m.overdue_dispatches, 'n')}${kv('Really spent', usd((S.d.finance || {}).billed_cost_cents), 'n')}${kv('Really earned', usd((S.d.finance || {}).revenue_cents), 'n')}<p class="m s">Counted from finished work. Practice money isn’t included.</p>`),
          om ? card(`<h2>Office metrics</h2>${kv('Health', scoreVal(om.health_index), 'n')}${kv('Harmony', scoreVal(om.harmony), 'n')}${kv('Efficiency', scoreVal(om.efficiency), 'n')}${kv('Quality', scoreVal(om.quality), 'n')}${kv('Readiness', scoreVal(om.readiness), 'n')}<div class="kv">${link('See department & staff metrics', { go: 'settings/advanced/metrics' })}</div>`) : ''));
  }
  acts.goal = () => dialog(`${dlgHead('Add a goal')}<form data-form="goal">${fld('What do you want to reach?', 'title', { req: true, ph: 'Ship the Pump Controller' })}<div class="g half">${fld('By', 'due', { type: 'date', v: monthOut(), req: true })}${fld('Finished pieces (optional)', 'n', { type: 'number', min: 1 })}</div>${dlgFoot('Add the goal')}</form>`);
  forms.goal = async (v) => { await send('POST', 'objectives', { title: v.title.trim(), due_at: new Date(v.due + 'T17:00').toISOString(), target: v.n ? { accepted_artifacts: Number(v.n) } : {} }); closeDialog(); await changed('Goal added.'); };
  acts.goalDone = async (id) => { await send('POST', `objectives/${enc(id)}/close`, {}); await changed('Done.'); };

  const parsed = (b) => { if (b && typeof b === 'object') return b; try { return JSON.parse(b || '{}'); } catch (_) { return {}; } };
  const httpUrl = (u) => (/^https?:\/\//.test(String(u || '')) ? u : '');
  function news() {
    const sig = items('signals', 'signals'); const live = items('briefs', 'briefs').filter((b) => b.status !== 'corrected'); const used = new Set(live.map((b) => b.signal_id));
    const feeds = items('feeds', 'feeds');
    const story = (b) => { const s = sig.find((x) => x.id === b.signal_id); const sb = parsed(s && s.body); const x = parsed(b.body); const pid = b.project_id || x.project_id; const u = httpUrl(sb.source);
      return card(`<div class="fl top-a">${ico('news', 'w')}<div class="t"><h3>${esc(sb.title || x.affected_summary || 'A story')}</h3><p class="m">${esc(sb.title ? x.affected_summary || sb.summary || '' : '')}${pid ? ` This is about ${esc(projName(pid))}.` : ''}</p>${x.recommended_action ? kv('What to do', x.recommended_action) : ''}<div class="fl wrap">${pid ? btn('Make it a task', { c: 'pri', act: 'newsTask', arg: b.id, scope: 'task.create' }) : ''}${u ? `<a class="b" href="${esc(u)}" target="_blank" rel="noopener noreferrer">Read the story</a>` : ''}${s ? btn('Something’s wrong', { c: 'pl', act: 'wrong', arg: s.id, scope: 'intelligence.ingest' }) : ''}</div></div></div>`); };
    const rest = sig.filter((s) => !used.has(s.id));
    return hd(live.length ? `${plural(live.length, 'story', 'stories')} ${live.length === 1 ? 'affects' : 'affect'} your work` : 'No news affects your work', 'News from the sites you approved. Nothing is acted on until you say so.', P3('projects/news'))
      + two(col(...live.map(story), rest.length ? sec('Others') + list(...rest.map((s) => { const b = parsed(s.body); return row(ico('news'), b.title || 'A story', b.summary || (b.published_at ? day(b.published_at) : ''), btn('Does it matter?', { act: 'brief', arg: s.id, scope: 'intelligence.ingest' })); })) : live.length ? '' : empty('Nothing yet', 'Stories show up here when an approved source has something new.'), `<div>${btn('Add a story yourself', { i: 'plus', act: 'story', scope: 'intelligence.ingest' })}</div>`),
        card(`<h2>Where news comes from</h2>${feeds.length ? feeds.map((f) => kvh(words(f.id), `<span class="${f.status === 'approved' ? 'a' : 'm'}">${f.status === 'approved' ? 'On' : f.status === 'paused' ? 'Paused' : 'Off'}</span>`)).join('') : '<p class="m s">No sources yet.</p>'}${btn('Add a source', { c: 'wide', i: 'plus', act: 'source', scope: 'project.enroll' })}<div class="kv">${link('Pause or remove a source', { go: 'settings/connections' })}</div>`));
  }
  acts.newsTask = async (id) => { const b = items('briefs', 'briefs').find((x) => x.id === id); const x = parsed(b.body); const pid = b.project_id || x.project_id; await send('POST', `projects/${enc(pid)}/tasks`, { task_id: slug((x.recommended_action || x.affected_summary || 'news').slice(0, 40)) + '-' + String(id).slice(0, 4), action: 'review', cost: Number(x.cost_cents || 0) }); await changed('Added to the project.'); go('projects/' + enc(pid)); };
  acts.wrong = (id) => confirm('What’s wrong with it?', 'The story is marked as corrected and stops affecting your projects.', 'Mark it wrong', async (v) => { await send('POST', `signals/${enc(id)}/correct`, { note: v.reason.trim() }); closeDialog(); await changed('Marked as wrong.'); }, { reason: 'What should it say?' });
  acts.brief = (id) => dialog(`${dlgHead('Does this affect a project?')}<form data-form="brief"><input type="hidden" name="signal_id" value="${esc(id)}"/>${fld('Project', 'project_id', { opts: projOpts() })}${fld('What does it change?', 'summary', { lines: 2, req: true })}${fld('What should we do?', 'action', { req: true })}${fld('Cost, in practice money', 'cost', { type: 'number', min: 0, step: '0.01', v: '0.00', pre: '$' })}${dlgFoot('Save')}</form>`);
  forms.brief = async (v) => { await send('POST', 'impact-briefs', { signal_id: v.signal_id, project_id: v.project_id, affected_summary: v.summary.trim(), recommended_action: v.action.trim(), cost_cents: Math.round(Number(v.cost || 0) * 100), authority: 'ceo' }); closeDialog(); await changed('Saved.'); };
  acts.story = () => dialog(`${dlgHead('Add a story')}<form data-form="story">${fld('Headline', 'title', { req: true })}${fld('Web address or source', 'source', { req: true })}${fld('What it says', 'summary', { lines: 3, req: true })}${fld('When it came out', 'at', { type: 'date', v: new Date().toISOString().slice(0, 10) })}${dlgFoot('Add it')}</form>`);
  forms.story = async (v) => { const now = new Date(); const at = new Date(v.at + 'T00:00'); await send('POST', 'signals', { source: v.source.trim(), title: v.title.trim(), summary: v.summary.trim(), published_at: (at < now ? at : now).toISOString(), observed_at: now.toISOString() }); closeDialog(); await changed('Added.'); };
  acts.source = () => dialog(`${dlgHead('Add a news source', 'Nothing is read from a site until you approve it here.')}<form data-form="source">${fld('Name', 'name', { req: true, ph: 'ESP32 releases' })}${fld('Feed address', 'url', { type: 'url', ph: 'https://', req: true })}${dlgFoot('Approve it')}</form>`);
  forms.source = async (v) => { await send('POST', 'feeds', { id: slug(v.name), url: v.url.trim() }); closeDialog(); await changed('Source added.'); };

  // ---------------------------------------------------------------- People
  const H3 = (on) => seg([['people', 'Staff'], ['people/departments', 'Departments'], ['people/hire', 'Hire']], on);
  const learning = (id) => items('people', 'assignments').filter((a) => (a.learner || a.employee_id || a.assignee) === id && a.status !== 'certified');
  function mood(p) {
    if (sessions().some((a) => (a.participants || []).includes(p.id))) return ['Working', 'a'];
    if (learning(p.id).length) return ['Training due', 'w'];
    return ['Free', ''];
  }
  pages.people = function people(main, sub, id) {
    if (sub === 'departments') return id ? department(id) : departments();
    if (sub === 'hire') return hire();
    if (sub) return personPage(main, sub);
    const all = staff(); const due = all.filter((p) => learning(p.id).length); const st = items('staffing').filter((x) => x.status === 'pending');
    const vacTotal = Number((S.d.openings || {}).vacant_count || 0);
    return hd(all.length ? `${plural(all.length, 'person works', 'people work')} here` : 'Nobody works here yet', all.length ? (due.length ? `${due.length === 1 ? 'One has' : due.length + ' have'} training that’s due.` : vacTotal ? `${plural(vacTotal, 'open position')} still unfilled across your departments.` : 'Everyone’s training is up to date and every position is filled.') : 'Fill all open positions in one click to get started.', (vacTotal ? btn(`Fill all ${vacTotal} open positions`, { c: 'pri', act: 'fillAllOpen', arg: String(vacTotal), scope: 'organization.write' }) : '') + H3('people'))
      + two(all.length ? list(...all.map((p) => { const s = mood(p); const isH = Boolean(p.is_human || p.employee_type === 'human'); return row(face(p), p.display_name, `${personJob(p)}, ${deptName(personDept(p))}`, `${isH ? pill('Human', 'h') : ''}${pill(s[0], s[1])}`, { go: 'people/' + enc(p.id) }); })) : empty('No staff yet', 'Fill every open seat across all departments in one click.', btn(vacTotal ? `Fill all ${vacTotal} open positions` : 'Hire people', { c: 'pri', act: vacTotal ? 'fillAllOpen' : undefined, arg: vacTotal ? String(vacTotal) : undefined, go: vacTotal ? undefined : 'people/hire', scope: 'organization.write' })),
        col(vacTotal ? card(`<h2>Open positions</h2><p class="m s">${esc(plural(vacTotal, 'position'))} currently open. Fill every head and team seat in one click with onboarding certified.</p>${btn(`Fill all ${vacTotal} open positions`, { c: 'pri wide', act: 'fillAllOpen', arg: String(vacTotal), scope: 'organization.write' })}`) : '',
          items('promotions').length || st.length ? card(`<h2>Needs your OK</h2>${items('promotions').map((x) => { const p = person(x.employee_id) || { id: x.employee_id, display_name: who(x.employee_id) }; return row(face(p), 'Promote ' + p.display_name, `${cap(levelName(x.employee_id, x.from_level))} to ${levelName(x.employee_id, x.to_level)}`, '', { c: 'c' }) + btn('Review', { c: 'ok wide', go: 'today/promotion/' + enc(x.id) }); }).join('')}${st.map((x) => row(ico('people'), staffLine(x), x.rationale, '', { c: 'c' }) + `<div class="fl">${btn('Yes', { c: 'ok wide', act: 'staffYes', arg: x.id, scope: 'organization.write' })}${btn('No', { c: 'wide', act: 'staffNo', arg: x.id, scope: 'organization.write' })}</div>`).join('')}`) : '',
          card(`<h2>Training</h2><p class="m s">${due.length ? esc(due.map((p) => p.display_name.split(' ')[0]).join(' and ')) + ' can’t take new work until theirs is done.' : 'Everyone can take new work.'}</p>${btn(due.length > 1 ? 'Schedule them all' : 'Schedule training', { c: 'wide', act: 'train', scope: 'organization.write' })}`),
          card(`<h2>Who’s missing?</h2><p class="m s">Look for departments that need another pair of hands.</p>${btn('Check now', { c: 'wide', act: 'scan', scope: 'organization.write' })}`)));
  };
  const jobName = (pos) => String(pos || '').split(':')[1] || words(pos);
  const staffLine = (x) => ({ hire: `${deptName(x.department_id)} needs a ${jobName(x.position_id)}`, promote: `Promote a ${jobName(x.position_id)}`, reassign: `Move a ${jobName(x.position_id)}`, retire_role: `Close the ${jobName(x.position_id)} job` }[x.kind] || words(x.kind));
  acts.staffYes = async (id) => { await send('POST', `staffing-proposals/${enc(id)}/decision`, { decision: 'approved' }); await changed('Approved.'); };
  acts.staffNo = async (id) => { await send('POST', `staffing-proposals/${enc(id)}/decision`, { decision: 'rejected' }); await changed('Turned down.'); };
  acts.train = async () => { const r = await send('POST', 'training/schedule', {}); await changed(`${plural((r.training || []).length, 'lesson')} scheduled.`); };
  acts.scan = async () => { await send('POST', 'staffing-proposals/scan', {}); await changed('Checked. Anything missing shows under Needs your OK.'); };

  function personPage(main, id) {
    const c = S.cache['person:' + id]; const p = person(id);
    if (!c || c.at < Date.now() - 15000) {
      Promise.all([get(`workers/${enc(id)}/card`), get(`employees/${enc(id)}/performance`).catch(() => ({})), get(`employees/${enc(id)}/training`).catch(() => ({})), get(`employees/${enc(id)}/ladder`).catch(() => null)])
        .then(([x, perf, tr, lad]) => { S.cache['person:' + id] = { card: x, perf, tr, lad, at: Date.now() }; }).catch((e) => { S.cache['person:' + id] = { error: e.message, at: Date.now() }; })
        .then(() => { if (S.route[1] === id && !main.querySelector('form.dirty')) redraw(); });
      if (!c) return hd(p ? p.display_name : 'One moment', p ? personJob(p) : '', '', ['people', 'People']);
    }
    if (c.error) return hd('That person isn’t here', c.error, btn('See everyone', { c: 'pri', go: 'people' }), ['people', 'People']);
    const x = c.card; const i = x.identity; const first = i.display_name.split(' ')[0]; const dp = personDept(i); const d = dept(dp);
    const promo = items('promotions').find((y) => y.employee_id === id); const lad = c.lad || x.ladder || {};
    const work = []; Object.values(S.details || {}).forEach((pr) => (pr.tasks || []).forEach((t) => { if (t.actor === id && t.status !== 'accepted') work.push([t, pr.id]); }));
    const now = sessions().filter((a) => (a.participants || []).includes(id)); const goalsL = c.perf.goals || []; const rev = (c.perf.points || []).slice(-1)[0];
    const jobsToo = (x.position_assignments || []).map((a) => a.title).filter((t) => t && t.toLowerCase() !== personJob(i).toLowerCase());
    const skills = [...new Set((x.custom_skills || []).concat((x.skills || []).map((s) => s.name)).filter(Boolean))];
    const model = x.assigned_model && (typeof x.assigned_model === 'string' ? x.assigned_model : x.assigned_model.profile_id || x.assigned_model.model);
    const voice = x.voice && typeof x.voice === 'object' ? x.voice : {};
    const voiceSummary = [voice.register ? cap(voice.register) : '', voice.voice_hint || '', voice.pitch ? `pitch ${voice.pitch}` : '', voice.rate ? `rate ${voice.rate}` : ''].filter(Boolean).join(', ');
    const customImg = x.sprite && x.sprite.custom_image ? x.sprite.custom_image : null;
    const customAttrs = x.custom_attributes && typeof x.custom_attributes === 'object' ? Object.entries(x.custom_attributes) : [];
    const isHuman = Boolean(x.is_human || x.employee_type === 'human' || i.is_human || i.employee_type === 'human');
    return `<button type="button" class="bk" data-go="people">${ic('back', 18)}People</button><div class="hd"><div class="fl who">${face(Object.assign({}, i, { sprite: x.sprite }), 84)}<div><div class="fl wrap" style="gap:10px"><h1 tabindex="-1">${esc(i.display_name)}</h1>${isHuman ? pill('Human', 'h') : pill('AI')}</div><p class="m">${esc(`${personJob(i)}, ${deptName(dp)}.`)} ${esc(i.background || i.headline || '')}</p></div></div><div class="r">${btn('Download .md', { i: 'doc', act: 'exportWorkerMd', arg: id })}${btn('Change how they look', { act: 'look', arg: id })}${isHuman ? '' : btn('Talk to ' + first, { c: 'pri', i: 'q', act: 'talk', arg: id })}</div></div>`
      + two(col(promo ? card(`<div class="fl">${ico('up', 'a')}<div class="t"><h2>Up for a promotion</h2><p class="m s">${esc(cap(levelName(id, promo.from_level)))} to ${esc(levelName(id, promo.to_level))}</p></div>${btn('Not yet', { act: 'notYet', arg: promo.id, scope: 'organization.write' })}${btn('Promote', { c: 'pri', act: 'promote', arg: promo.id, scope: 'organization.write' })}</div>`) : '',
        sec('Working on'), work.length || now.length ? list(...work.map(([t, pid]) => row(ico('box'), taskName(t), projName(pid), taskPill(t.status), { go: 'projects/' + enc(pid) })), ...(work.length ? [] : now.map((a) => row(ico('clock'), doing(a), 'Since ' + clock(a.started_at), pill('Working', 'a'))))) : card('<p class="m">Free for new work.</p>'),
        (x.responsibilities || []).length || (x.operating_guidelines || []).length || (x.decision_principles || []).length
          ? sec('Role blueprint') + card(`${(x.responsibilities || []).length ? `<h3>Responsibilities</h3><ul class="cw-ul">${x.responsibilities.map((r) => `<li>${esc(r)}</li>`).join('')}</ul>` : ''}${(x.operating_guidelines || []).length ? `<h3>Operating guidelines</h3><ul class="cw-ul">${x.operating_guidelines.map((r) => `<li>${esc(r)}</li>`).join('')}</ul>` : ''}${(x.decision_principles || []).length ? `<h3>Decision principles</h3><ul class="cw-ul">${x.decision_principles.map((r) => `<li>${esc(r)}</li>`).join('')}</ul>` : ''}`)
          : '',
        `<div class="sb sec"><h2>Goals</h2>${link('Add a goal', { act: 'pGoal', arg: id, scope: 'organization.write' })}</div>`, goalsL.length ? list(...goalsL.map((g) => row(ico('flag'), g.title, `Set by ${who(g.set_by)}. ${g.period}`, num('Target ' + g.target)))) : card('<p class="m">No goals set.</p>'),
        sec('Training'), card(`${kv('Finished', plural((c.tr.records || []).filter((r) => r.certified_at).length, 'lesson'))}${kv('Still to do', (c.tr.due || []).length ? c.tr.due.map(words).join(', ') : 'Nothing')}${(c.tr.due || []).length ? `<div class="gap">${btn('Complete & certify training', { c: 'ok wide', act: 'certifyEmp', arg: id, scope: 'organization.write' })}</div>` : ''}`)),
      col(card(`<h2>About ${esc(first)}</h2>${kv('Type', isHuman ? 'Human' : 'AI')}${kv('Reports to', d ? 'Head of ' + d.name : 'Nobody')}${x.seniority ? kv('Experience', cap(x.seniority)) : ''}${lad.current_level ? kv('Level', `${lad.current_level.level_index}, ${lad.current_level.title}`) : ''}${isHuman ? '' : kv('Thinks with', model ? A.aiName(model) : 'Not set')}${kv('Good at', skills.slice(0, 6).join(', ') || 'Not written down')}${kv('Manner', (x.personality_traits || []).map((t, n) => (n ? t.toLowerCase() : cap(t))).join(', ') || 'Not written down')}${x.work_style ? kv('Works', x.work_style) : ''}${x.communication_style ? kv('Talks', x.communication_style) : ''}${x.viewpoint ? kv('Point of view', x.viewpoint) : ''}${(x.tools || []).length ? kv('Tools', x.tools.join(', ')) : ''}${voiceSummary ? kv('Voice', voiceSummary) : ''}${customImg ? kv('Custom sprite', `${customImg.filename} (${customImg.width}×${customImg.height})`) : ''}${jobsToo.length ? kv('Also does', jobsToo.join(', ')) : ''}${customAttrs.map(([k, v]) => kv(words(k), String(v))).join('')}<div class="kv">${link('Change these', { act: 'editPerson', arg: id, scope: 'organization.write' })}</div>`),
        card(`<h2>Last review</h2>${rev ? `<div class="big">${esc(rev.score)}</div><p class="m s">out of 100. ${esc(who(rev.reviewer))}, ${esc(day(rev.at))}</p>` : '<p class="m s">Not reviewed yet.</p>'}${btn('Write a review', { c: 'wide', act: 'review', arg: id, scope: 'organization.write' })}`),
        !promo && lad.next_level ? btn(`Put up for level ${lad.next_level.level_index}`, { c: 'wide', act: 'putUp', arg: `${id}|${lad.next_level.id}`, scope: 'organization.write' }) : ''));
  }
  const forget = (id) => { delete S.cache['person:' + id]; };
  acts.look = async (id) => {
    openWorkerCard(id); // eslint-disable-line no-undef
    dialog(`${dlgHead('Change how they look')}<div class="host"></div><div class="fl end">${btn('Done', { act: 'lookDone', arg: id })}</div>`, { wide: true, after: (el) => { A.mount(el.querySelector('.host'), ['worker-card']); } });
  };
  acts.lookDone = async (id) => { closeDialog(); forget(id); await A.refresh(); };
  const from = (x) => { const ai = x.profile_id || x.model; return ai ? `<div class="m s">${esc(A.aiName(ai))}${x.cost_cents ? ', ' + usd(x.cost_cents) : ''}</div>` : ''; };
  acts.talk = async (id) => {
    const p = person(id) || { id, display_name: who(id) }; const first = p.display_name.split(' ')[0];
    const past = await get(`employees/${enc(id)}/interactions?limit=25`).catch(() => ({ interactions: [] }));
    const say = (x) => `<div class="msg me">${esc(x.prompt)}</div><div class="msg">${esc(x.response || x.reply || '')}${from(x)}</div>`;
    dialog(`<div class="fl">${face(p, 56)}<div class="t"><h3 id="fs-dlg-t">${esc(p.display_name)}</h3><p class="m s">Answers use real AI money.</p></div>${btn('', { i: 'x', act: 'close', c: 'sq pl', aria: 'Close' })}</div><div class="chat" aria-live="polite">${(past.interactions || []).map(say).join('') || `<p class="m s">Ask ${esc(first)} how things are going, or say what to do next.</p>`}</div><form data-form="talk"><input type="hidden" name="id" value="${esc(id)}"/><div class="fl wrap">${['How is it going?', 'What’s in your way?', 'What should we do next?'].map((q) => `<button type="button" class="tog" data-act="fillIn" data-arg="message|${esc(q)}">${esc(q)}</button>`).join('')}</div>${fld('Your message', 'message', { lines: 2, req: true })}<p class="err" role="alert"></p><div class="fl end">${btn('Send', { c: 'pri', submit: true, scope: 'organization.write' })}</div></form>`, { wide: true, after: (el) => { const c = el.querySelector('.chat'); c.scrollTop = c.scrollHeight; } });
  };
  forms.talk = async (v, f) => {
    const chat = f.parentNode.querySelector('.chat'); const b = f.querySelector('[type=submit]'); b.textContent = 'Waiting for an answer';
    try { const r = await send('POST', `employees/${enc(v.id)}/interact`, { message: v.message.trim() }); const hint = chat.querySelector('p.m'); if (hint) hint.remove(); chat.insertAdjacentHTML('beforeend', `<div class="msg me">${esc(v.message)}</div><div class="msg">${esc(r.reply || r.response || '')}${from(r)}</div>`); chat.scrollTop = chat.scrollHeight; f.reset(); f.classList.remove('dirty'); } finally { b.textContent = 'Send'; }
  };
  const csv = (s) => s.split(',').map((x) => x.trim()).filter(Boolean);
  acts.editPerson = (id) => { const x = S.cache['person:' + id].card; const i = x.identity; const curType = (x.is_human || x.employee_type === 'human') ? 'human' : 'ai'; dialog(`${dlgHead('About ' + i.display_name)}<form data-form="editPerson"><input type="hidden" name="id" value="${esc(id)}"/><div class="g half">${fld('Name', 'name', { v: i.display_name, req: true })}${fld('Type', 'employee_type', { opts: [['ai', 'AI employee'], ['human', 'Human employee']], v: curType })}</div>${fld('Headline', 'headline', { v: i.headline || '' })}${fld('Background', 'background', { lines: 3, v: i.background || '', req: true })}${fld('Manner', 'traits', { v: (x.personality_traits || []).join(', '), help: 'Put a comma between each.' })}${fld('Good at', 'skills', { v: (x.custom_skills || []).join(', '), help: 'Put a comma between each.' })}${fld('How they work', 'style', { v: x.work_style })}${dlgFoot('Save')}</form>`); };
  forms.editPerson = async (v) => { await send('PATCH', `workers/${enc(v.id)}/profile`, { display_name: v.name.trim(), employee_type: v.employee_type, headline: (v.headline || '').trim(), background: (v.background || '').trim(), personality_traits: csv(v.traits), skills: csv(v.skills), work_style: v.style.trim() }); closeDialog(); forget(v.id); await changed('Saved.'); };
  acts.pGoal = (id) => dialog(`${dlgHead('Add a goal')}<form data-form="pGoal"><input type="hidden" name="id" value="${esc(id)}"/>${fld('What should they reach?', 'title', { req: true })}<div class="g half">${fld('How many', 'target', { type: 'number', min: 0, v: 1, req: true })}${fld('When', 'period', { v: 'By ' + new Date(Date.now() + 90 * 864e5).toLocaleDateString('en-US', { month: 'long', year: 'numeric' }), req: true })}</div>${dlgFoot('Add the goal')}</form>`);
  forms.pGoal = async (v) => { await send('POST', `employees/${enc(v.id)}/goals`, { title: v.title.trim(), target: Number(v.target), period: v.period.trim() }); closeDialog(); forget(v.id); await changed('Goal added.'); };
  acts.review = (id) => dialog(`${dlgHead('Write a review')}<form data-form="review"><input type="hidden" name="id" value="${esc(id)}"/>${fld('Score, from 0 to 100', 'score', { type: 'number', min: 0, v: 80, req: true })}${fld('What did you see?', 'notes', { lines: 4, req: true })}${dlgFoot('Save the review')}</form>`);
  forms.review = async (v) => { await send('POST', `employees/${enc(v.id)}/reviews`, { score: Number(v.score), notes: v.notes.trim() }); closeDialog(); forget(v.id); await changed('Review saved.'); };
  acts.putUp = async (arg) => { const [id, l] = arg.split('|'); await send('POST', `employees/${enc(id)}/promotions`, { to_level_id: l }); forget(id); await changed('Put up for promotion. It’s on Today for your OK.'); };

  // departments
  const crew = (id) => staff().filter((p) => personDept(p) === id);
  function departments() {
    const all = depts(); const open = all.filter(isOpen); const shut = all.filter((d) => !seatFilled(d)); const vac = items('openings', 'vacant_openings');
    const vacTotal = Number((S.d.openings || {}).vacant_count || vac.length || 0);
    const div = items('divisions', 'divisions').filter((d) => d.status === 'proposed');
    return hd(`${open.length} of ${all.length} departments are open`, shut.length ? `${shut.length === 1 ? 'One has' : shut.length + ' have'} no one in charge yet.` : vacTotal ? `${plural(vacTotal, 'open position')} ready to fill.` : 'Every department has someone in charge.', (vacTotal ? btn(`Fill all ${vacTotal} open positions`, { c: 'pri', act: 'fillAllOpen', arg: String(vacTotal), scope: 'organization.write' }) : '') + H3('people/departments'))
      + two(list(...all.map((d) => { const n = crew(d.id).length; const v = vac.filter((o) => o.department_id === d.id && !o.is_head).length; return row(ico('people', isOpen(d) ? 'a' : ''), d.name, seatFilled(d) ? d.head_title : 'No one in charge', `<span class="m s">${esc(n ? plural(n, 'person', 'people') : 'No staff yet')}${v ? ', ' + esc(plural(v, 'empty seat')) : ''}</span>${pill(isOpen(d) ? 'Open' : 'Closed', isOpen(d) ? 'a' : '')}`, { c: 'c', go: 'people/departments/' + enc(d.id) }); })),
        col(card(`<h2>Grow the company</h2><p class="m s">Ready-made groups of departments.</p>${items('packs', 'industry_packs').map((x) => kvh(words(x.industry || x.id), link('Look', { act: 'pack', arg: x.id }))).join('') || '<p class="m s">None to show.</p>'}`),
          ...div.map((d) => card(`<div class="fl">${ico('up', 'w')}<div><h2>${esc(d.name)} is ready to open</h2><p class="m s">You planned it. It waits for your OK</p></div></div>${btn('Open it', { c: 'ok wide', act: 'openDiv', arg: d.id, scope: 'organization.write' })}`)),
          btn('Build with AI Architect Chat', { c: 'pri wide', i: 'q', act: 'openArchitect', arg: 'department|', scope: 'organization.write' }),
          btn('Add a department manually', { c: 'wide', i: 'plus', act: 'addDept', scope: 'organization.write' }), btn('Change the order, or see every seat', { c: 'pl wide', go: 'settings/advanced/departments' })));
  }
  acts.pack = (id) => { const x = items('packs', 'industry_packs').find((y) => y.id === id); const n = (l) => (l || []).map((y) => (typeof y === 'string' ? deptName(y) : y.name || deptName(y.id))).join(', '); dialog(`${dlgHead(words(x.industry || x.id), 'Planning it changes nothing until you open it.')}${kv('Small', n(x.minimal_departments))}${kv('Full', n(x.full_departments))}<form data-form="pack"><input type="hidden" name="id" value="${esc(id)}"/>${fld('Name for it', 'name', { req: true, v: words(x.industry || x.id) })}${fld('Size', 'mode', { opts: [['minimal', 'Small'], ['full', 'Full']] })}${dlgFoot('Plan it', { scope: 'organization.write' })}</form>`, { wide: true }); };
  forms.pack = async (v) => { await send('POST', 'divisions/proposals', { pack_id: v.id, name: v.name.trim(), mode: v.mode }); closeDialog(); await changed('Planned. Open it when you’re ready.'); };
  acts.openDiv = (id) => { const d = items('divisions', 'divisions').find((x) => x.id === id); confirm(`Open ${d.name}?`, 'Its departments open and can take work.', 'Open it', async () => { await send('POST', `divisions/${enc(id)}/activate`, {}); closeDialog(); await changed(d.name + ' is open.'); }); };
  const linesArr = (s) => String(s || '').split(/\r?\n/).map((x) => x.replace(/^\s*[-•*]+\s*/, '').trim()).filter(Boolean);
  const fmtGoals = (gs) => (Array.isArray(gs) ? gs : []).map((g) => (g && typeof g === 'object' ? (g.target ? `${g.title} (${g.target})` : g.title) : String(g || ''))).filter(Boolean);
  acts.addDept = () => { const t = [...new Set(depts().map((d) => d.room_type))]; dialog(`${dlgHead('Add a department', 'Fill in manually or switch to the AI Architect chat to draft rules, context, goals, and ideal staff.')}<div style="margin-bottom:12px">${btn('Use AI Architect Chat instead', { c: 'ok wide', i: 'q', act: 'openArchitect', arg: 'department|', scope: 'organization.write' })}</div><form data-form="addDept">${fld('Name', 'name', { req: true })}${fld('What’s it for?', 'mission', { lines: 2, req: true })}<div class="g half">${fld('Title of the person in charge', 'head', { req: true, ph: 'Head of Research' })}${fld('Kind of room', 'room', { opts: t.map((x) => [x, words(x)]) })}</div>${fld('Department context', 'context', { lines: 2, ph: 'Operational scope, workflows, handoffs…' })}<div class="g half">${fld('Rules (one per line)', 'rules', { lines: 3, ph: 'One operational rule per line' })}${fld('Goals (one per line)', 'goals', { lines: 3, ph: 'One measurable goal per line' })}</div><label class="fl" style="gap:8px;margin-top:12px;cursor:pointer"><input type="checkbox" name="auto_place_room" checked/><span>Auto-place room on the 3D HQ floorplan</span></label>${dlgFoot('Add it')}</form>`, { wide: true }); };
  forms.addDept = async (v) => { await send('POST', 'org/departments', { id: slug(v.name), name: v.name.trim(), head_title: v.head.trim(), mission: v.mission.trim(), measures: [], room_type: v.room, initially_active: true, default_model_profile: 'mock-text', context: (v.context || '').trim(), rules: linesArr(v.rules), goals: linesArr(v.goals), auto_place_room: Boolean(v.auto_place_room) }); closeDialog(); await changed(v.name + ' is added.'); };
  function department(id) {
    const d = dept(id);
    if (!d) return hd('That department isn’t here', '', btn('See departments', { c: 'pri', go: 'people/departments' }), ['people/departments', 'Departments']);
    const c = crew(id); const jobs = (d.positions || []); const r = rooms().find((x) => x.department_id === id); const box = items('headInbox').filter((x) => x.department_id === id && x.status === 'queued_for_head');
    const rules = Array.isArray(d.rules) ? d.rules : [];
    const goalsList = fmtGoals(d.goals);
    const hasCharter = Boolean((d.context && d.context.trim()) || rules.length || goalsList.length);
    const deptVac = Number(((S.d.openings || {}).vacant_by_department || {})[id] || 0);
    const isInvDept = ['research', 'portfolio', 'risk'].includes(id);
    return hd(d.name, d.mission || '', (isInvDept ? btn('Investments lab', { c: 'ok', i: 'chart', go: 'money/investments' }) : '') + (deptVac ? btn(`Fill ${deptVac} open seat${deptVac === 1 ? '' : 's'}`, { c: 'ok', act: 'fillDeptOpen', arg: `${id}|${deptVac}`, scope: 'organization.write' }) : '') + (r ? btn('Go to their room', { go: 'office/room/' + enc(r.id) }) : '') + btn('AI Architect & Auto-Hire', { c: 'ok', i: 'q', act: 'openArchitect', arg: 'department|' + id, scope: 'organization.write' }) + btn('Hire someone', { c: 'pri', go: 'people/hire/' + enc(id) }), ['people/departments', 'Departments'])
      + two(col(box.length ? sec('Work to hand out') + list(...box.map((x) => row(ico('box', 'w'), projName(x.project_id), x.brief || 'New work', num('Up to ' + usd(x.budget_cents)) + btn('Give to someone', { c: 'ok', act: 'assign', arg: x.id })))) : '',
        sec('Who works here'), c.length ? list(...c.map((p) => { const s = mood(p); const isH = Boolean(p.is_human || p.employee_type === 'human'); return row(face(p), p.display_name, personJob(p), `${isH ? pill('Human', 'h') : ''}${pill(s[0], s[1])}`, { go: 'people/' + enc(p.id) }); })) : empty('No staff yet', 'Hire someone, or fill the top job first.'),
        sec('Context, rules & goals') + (hasCharter
          ? card(`${d.context ? `<h3>Context</h3><p class="say m">${esc(d.context)}</p>` : ''}${rules.length ? `<h3 style="margin-top:${d.context ? '14px' : '0'}">Rules</h3><ul class="cw-ul">${rules.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}${goalsList.length ? `<h3 style="margin-top:14px">Goals</h3><ul class="cw-ul">${goalsList.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}`)
          : card(`<p class="m s">No department context, rules, or goals written yet.</p>${btn('Fill with AI Architect Chat', { c: 'ok wide', i: 'q', act: 'openArchitect', arg: 'department|' + id, scope: 'organization.write' })}`)),
        jobs.length ? sec('Jobs') + card(jobs.map((j) => { const on = (d.assignments || []).filter((a) => a.position_id === j.id); return kvh(j.title, on.length ? on.map((a) => `${esc(who(a.principal_id))} ${link('Take off', { act: 'takeOff', arg: a.id, scope: 'organization.write' })}`).join('<br>') : link('Give to someone', { act: 'giveJob', arg: j.id, scope: 'organization.write' })); }).join('')) : ''),
      col(card(`<h2>In charge</h2>${kv(d.head_title, seatFilled(d) ? (person(d.seat.principal_id) ? who(d.seat.principal_id) : 'Filled') : 'Nobody')}${btn(seatFilled(d) ? 'Put someone else in charge' : 'Put someone in charge', { c: 'ok wide', act: 'head', arg: id, scope: 'organization.write' })}${seatFilled(d) ? btn('Leave it empty', { c: 'pl wide', act: 'noHead', arg: id, scope: 'organization.write' }) : ''}`), btn('Add a job', { c: 'wide', i: 'plus', act: 'addJob', arg: id, scope: 'organization.write' }), btn('Change this department', { c: 'wide', act: 'editDept', arg: id, scope: 'organization.write' }), d.origin !== 'seed' ? btn('Close it for good', { c: 'pl wide', act: 'retire', arg: id, scope: 'organization.write' }) : ''));
  }
  const peopleOpts = () => staff().map((p) => [p.id, `${p.display_name}, ${deptName(personDept(p))}`]);
  acts.head = (id) => dialog(`${dlgHead('Who’s in charge of ' + deptName(id) + '?')}<form data-form="head"><input type="hidden" name="id" value="${esc(id)}"/>${fld('Person', 'principal_id', { opts: peopleOpts() })}${dlgFoot('Put them in charge')}</form>`);
  forms.head = async (v) => { await send('POST', 'org/heads', { department_id: v.id, principal_id: v.principal_id }); closeDialog(); await changed('Done.'); };
  acts.noHead = (id) => confirm(`Leave ${deptName(id)} with no one in charge?`, 'New work for this department will wait until someone is.', 'Leave it empty', async () => { await send('POST', 'org/heads', { department_id: id, vacate: true }); closeDialog(); await changed('Done.'); }, { danger: true });
  acts.addJob = (id) => dialog(`${dlgHead('Add a job to ' + deptName(id))}<form data-form="addJob"><input type="hidden" name="id" value="${esc(id)}"/>${fld('Job title', 'title', { req: true })}${dlgFoot('Add the job')}</form>`);
  forms.addJob = async (v) => { await send('POST', 'org/positions', { department_id: v.id, title: v.title.trim() }); closeDialog(); await changed('Job added.'); };
  acts.giveJob = (pos) => dialog(`${dlgHead('Who does this job?', jobName(pos))}<form data-form="giveJob"><input type="hidden" name="pos" value="${esc(pos)}"/>${fld('Person', 'principal_id', { opts: peopleOpts() })}${dlgFoot('Give them the job')}</form>`);
  forms.giveJob = async (v) => { await send('POST', 'org/assignments', { position_id: v.pos, principal_id: v.principal_id }); closeDialog(); await changed('Done.'); };
  acts.takeOff = (id) => confirm('Take them off this job?', 'They stay with the company.', 'Take them off', async () => { await send('POST', 'org/assignments', { assignment_id: id, release: true }); closeDialog(); await changed('Done.'); });
  acts.editDept = (id) => { const d = dept(id); dialog(`${dlgHead('Change ' + d.name, 'Edit fields directly or use the AI Architect Chat to draft context, rules, and goals.')}<div style="margin-bottom:12px">${btn('Fill rules, context & goals with AI Chat', { c: 'ok wide', i: 'q', act: 'openArchitect', arg: 'department|' + id, scope: 'organization.write' })}</div><form data-form="editDept"><input type="hidden" name="id" value="${esc(id)}"/>${fld('Name', 'name', { v: d.name, req: true })}${fld('What’s it for?', 'mission', { v: d.mission, lines: 2, req: true })}${fld('Title of the person in charge', 'head', { v: d.head_title, req: true })}${fld('Department context', 'context', { v: d.context || '', lines: 3 })}<div class="g half">${fld('Rules (one per line)', 'rules', { v: (d.rules || []).join('\n'), lines: 4 })}${fld('Goals (one per line)', 'goals', { v: fmtGoals(d.goals).join('\n'), lines: 4 })}</div>${dlgFoot('Save')}</form>`, { wide: true }); };
  forms.editDept = async (v) => { await send('PATCH', `org/departments/${enc(v.id)}`, { name: v.name.trim(), mission: v.mission.trim(), head_title: v.head.trim(), context: (v.context || '').trim(), rules: linesArr(v.rules), goals: linesArr(v.goals) }); closeDialog(); await changed('Saved.'); };
  acts.retire = (id) => confirm(`Close ${deptName(id)} for good?`, 'It leaves the company and can’t take work.', 'Close it', async () => { await send('POST', `org/departments/${enc(id)}/retire`, {}); closeDialog(); go('people/departments'); await changed('Closed.'); }, { danger: true });
  acts.assign = (id) => { const x = items('headInbox').find((y) => y.id === id); dialog(`${dlgHead('Who should do it?', projName(x.project_id))}<form data-form="assign"><input type="hidden" name="id" value="${esc(id)}"/>${fld('Person', 'assignee', { opts: crew(x.department_id).map((p) => [p.id, p.display_name]) })}${fld('Kind of work', 'action', { opts: [['draft', 'Write or make something'], ['review', 'Check something'], ['prepare_pr', 'Prepare code for GitHub']] })}${fld('At most, in practice money', 'cost', { type: 'number', min: 0, step: '0.01', v: (x.budget_cents / 100).toFixed(2), pre: '$', req: true })}${dlgFoot('Give it to them')}</form>`); };
  forms.assign = async (v) => { await send('POST', `dispatches/${enc(v.id)}/assign`, { assignee: v.assignee, action: v.action, cost_cents: Math.round(Number(v.cost) * 100) }); closeDialog(); await changed('Handed over.'); };

  // hire
  function hire() {
    const o = S.d.openings || {}; const vac = o.vacant_openings || []; const all = o.all_positions || []; const seen = new Set(vac.map((x) => x.position_id));
    const jobs = vac.concat(all.filter((x) => !seen.has(x.position_id))); const cs = items('candidates', 'candidates').filter((c) => c.status === 'draft' || c.status === 'applicant');
    const ready = !!((o.api_connection || S.d.conn || {}).connected && o.best_model); const n = Number(o.minimum_operating_vacant_count || 0); const miss = o.minimum_operating_openings || [];
    const totalVac = Number(o.vacant_count || vac.length || 0); const nonHeadVac = Number(o.vacant_non_head_count || Math.max(0, totalVac - n));
    const targets = [...new Set(cs.map((c) => c.target_position_id))]; const by = cs[0] && (cs[0].generated_by_profile_id || cs[0].generated_by_model);
    const want = S.route[2]; const jv = (x) => `${x.department_id}||${x.position_id}`; const pick = jobs.find((x) => x.department_id === want);
    const cardOf = (c) => `<div class="card cand"><div class="fl">${face(c, 64)}<div><h3>${esc(c.display_name)}</h3><span class="m s">${esc({ senior: 'Senior', mid: 'Mid-level', junior: 'Junior' }[c.seniority] || words(c.seniority || 'mid'))}${targets.length > 1 ? '. ' + esc(jobName(c.target_position_id)) + ', ' + esc(deptName(c.target_department_id)) : ''}</span></div></div><p>${esc(c.background || c.bio || c.headline || '')}</p><div class="fl wrap">${(c.personality_traits || []).slice(0, 3).map((t) => pill(cap(t))).join('')}${(c.skills || []).slice(0, 2).map((t) => pill(t)).join('')}</div>${btn('Hire ' + c.display_name.split(' ')[0], { c: 'ok wide', act: 'hire', arg: c.id, scope: 'organization.write' })}<div class="fl">${btn('Change details', { act: 'cand', arg: c.id, scope: 'organization.write' })}${btn('Pass', { c: 'pl', act: 'pass', arg: c.id, scope: 'organization.write' })}</div></div>`;
    return hd(cs.length ? `${plural(cs.length, 'person', 'people')} for ${targets.length === 1 ? 'one job' : plural(targets.length, 'job')}` : 'Find someone new', cs.length ? `${targets.length === 1 ? jobName(targets[0]) + ', ' + deptName(cs[0].target_department_id) + '. ' : ''}${by ? 'Written for you by ' + A.aiName(by) + '.' : ''}` : totalVac ? `${plural(totalVac, 'open position')} across your departments — fill all of them in one click or search for individual hires.` : 'Every open position is filled! You can still add extra teammates below.', H3('people/hire'))
      + (totalVac ? card(`<div class="fl">${ico('people', 'a')}<div class="t"><h2>Fill all ${totalVac} open position${totalVac === 1 ? '' : 's'} in one click</h2><p class="m s">${n ? `${plural(n, 'department head')} and ` : ''}${plural(nonHeadVac, 'team role')}. Uses your AI when connected (instant starter roster otherwise) and certifies onboarding so everyone can start working immediately.</p></div><div class="fl wrap">${btn(`Fill all ${totalVac} open positions`, { c: 'pri', act: 'fillAllOpen', arg: String(totalVac), scope: 'organization.write' })}${n ? btn(`Heads only (${n})`, { c: 'ok', act: 'fillAll', arg: n, scope: 'organization.write', off: !ready }) : ''}</div></div>`) : '')
      + card(`<form data-form="find" class="g find4">${fld('Job to fill', 'job', { v: pick ? jv(pick) : '', opts: [['', 'Any empty job']].concat(jobs.map((x) => [jv(x), `${x.title}, ${x.department_name}${x.vacant ? '' : ' (one more)'}`])) })}${fld('Anyone in mind? (optional)', 'focus', { ph: 'Patient, knows small electronics' })}${fld('How many', 'count', { v: 3, opts: [1, 2, 3, 4, 5].map((x) => [x, plural(x, 'person', 'people')]) })}${btn(cs.length ? 'Find more people' : 'Find people', { c: cs.length ? 'ok' : 'pri', submit: true, scope: 'organization.write', off: !ready })}</form><p class="err" role="alert"></p>`)
      + (cs.length ? `<div class="g three">${cs.map(cardOf).join('')}</div>` : '')
      + card(`<div class="fl">${ico('q', 'a')}<div class="t"><h2>AI Architect Chat — Create ideal employees &amp; auto-hire</h2><p class="m s">Describe the team or capabilities you need. The AI Architect designs ideal employees and auto-hires them into the appropriate departments and seats.</p></div><div class="fl wrap">${btn('Open AI Hiring Architect', { c: 'pri', i: 'q', act: 'openArchitect', arg: 'employees|' + (want || ''), scope: 'organization.write' })}</div></div>`)
      + card(`<div class="fl">${ico('doc', 'a')}<div class="t"><h2>Create a custom worker from .md + sprite</h2><p class="m s">Upload a Markdown worker blueprint (<code>.md</code>) and optional PNG, WebP, or JPEG sprite image to create a fully developed employee with all attributes, traits, skills, voice, goals, and appearance.</p></div><div class="fl wrap">${btn('Download .md template', { i: 'doc', act: 'dlTemplate' })}${btn('Create from .md + sprite', { c: 'ok', i: 'plus', act: 'customWorker', scope: 'organization.write' })}</div></div>`)
      + (n && miss.length ? card(`<div class="fl">${ico('people')}<div class="t"><h2>${n === 1 ? 'One department has' : n + ' departments have'} no one in charge</h2><p class="m s">${esc(miss.map((x) => x.department_name || deptName(x.department_id)).join(', ') + '. ')}We can pick the best person for each.</p></div>${btn(n === 1 ? 'Fill it' : `Fill all ${n}`, { c: 'ok', act: 'fillAll', arg: n, scope: 'organization.write', off: !ready })}</div>`) : '')
      + `<div class="fl">${btn('Write someone’s details yourself', { c: 'pl', act: 'byHand', scope: 'organization.write' })}${btn('See everyone you hired or passed on', { c: 'pl', go: 'settings/advanced/hiring' })}</div>`;
  }
  acts.dlTemplate = async () => { await A.downloadText('workers/blueprint/template?raw=1', 'custom-worker-template.md'); toast('Template downloaded.'); };
  acts.exportWorkerMd = async (id) => { await A.downloadText(`workers/${enc(id)}/blueprint.md`, `${id}.md`); toast('Worker blueprint downloaded.'); };
  acts.customWorker = async () => {
    let tplData = S.cache['cw:tpl'];
    if (!tplData) {
      try { tplData = await get('workers/blueprint/template'); S.cache['cw:tpl'] = tplData; } catch (_) { tplData = { markdown: '', departments: [] }; }
    }
    const st = { spriteB64: null, spriteName: null };
    S.cache['cw:state'] = st;
    dialog(
      `${dlgHead('Create custom worker from .md + sprite', 'Follows docs/27-custom-worker-format.md (format_version: 1).')}`
      + `<form data-form="customWorker" id="cw-form">`
      + `<div class="cw-grid">`
      + `<div class="cw-drop"><label class="fld"><span class="lb">Worker blueprint (.md)</span><input type="file" id="cw-md-file" accept=".md,.markdown,text/markdown,text/plain"/></label><div class="fl wrap"><button type="button" class="b" id="cw-load-example">Load example</button><button type="button" class="b" data-act="dlTemplate">Download template</button></div></div>`
      + `<div class="cw-drop"><label class="fld"><span class="lb">Custom sprite image (optional · PNG, WebP, JPEG)</span><input type="file" id="cw-sprite-file" accept="image/png,image/webp,image/jpeg"/></label><div class="fl" id="cw-sprite-preview"><span class="m s">16–2048 px, max 2 MB. Square transparent PNG/WebP looks best in 2D &amp; 3D HQ.</span></div></div>`
      + `</div>`
      + `<label class="fld"><span class="lb">Markdown blueprint content</span><textarea name="markdown" id="cw-md-text" class="cw-md" rows="13" required placeholder="Paste or upload a worker .md blueprint with --- YAML frontmatter --- and ## sections"></textarea></label>`
      + `<div class="fl sb"><button type="button" class="b ok" id="cw-validate-btn">Validate &amp; preview</button><span class="m s" id="cw-status"></span></div>`
      + `<div id="cw-preview-box" class="cw-prev" hidden></div>`
      + `<p class="err" role="alert"></p>`
      + `<div class="fl end">${btn('Cancel', { act: 'close' })}${btn('Create & hire worker', { c: 'pri', submit: true, scope: 'organization.write' })}</div>`
      + `</form>`,
      {
        wide: true,
        after: (el) => {
          const mdInput = el.querySelector('#cw-md-file');
          const spInput = el.querySelector('#cw-sprite-file');
          const mdArea = el.querySelector('#cw-md-text');
          const spPrev = el.querySelector('#cw-sprite-preview');
          const prevBox = el.querySelector('#cw-preview-box');
          const stEl = el.querySelector('#cw-status');
          const renderPrev = (res) => {
            prevBox.hidden = false;
            const p = res.parsed || {};
            const r = res.resolved || {};
            const errs = res.errors || [];
            const warns = res.warnings || [];
            prevBox.innerHTML = `<div class="fl sb"><strong>${res.valid ? 'Ready to hire' : 'Validation errors found'}</strong>${pill(res.valid ? 'Valid v1' : plural(errs.length, 'error'), res.valid ? 'a' : 'w')}</div>`
              + (errs.length ? `<ul class="cw-err-list">${errs.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : '')
              + (warns.length ? `<ul class="cw-warn-list">${warns.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : '')
              + (p.display_name ? `<div class="cw-meta">${kv('Name & ID', `${p.display_name} (${r.employee_id || p.employee_id || 'auto'})`)}${kv('Department & role', `${r.department_name || p.department || '—'} · ${p.title || '—'}${r.assign_as_head ? ' (Department Head)' : ''}`)}${kv('Experience & level', `${cap(p.seniority || 'mid')}${r.career_level ? ` · Level ${r.career_level.level_index} (${r.career_level.title})` : ''}`)}${kv('Traits & skills', `${(p.personality_traits || []).length} traits, ${(p.skills || []).length} skills, ${(p.goals || []).length} goals`)}${res.sprite_image_meta ? kv('Sprite image', `${res.sprite_image_meta.filename} (${res.sprite_image_meta.width}×${res.sprite_image_meta.height}, ${Math.round(res.sprite_image_meta.size_bytes / 1024)} KB)`) : kv('Sprite fallback', r.sprite ? `${r.sprite.sprite_set} · ${r.sprite.body} · ${r.sprite.palette}` : 'Default')}</div>` : '');
          };
          const runPreview = async () => {
            const md = mdArea.value.trim();
            if (!md) { stEl.textContent = 'Add or upload a .md blueprint first.'; return; }
            stEl.textContent = 'Validating…';
            try {
              const res = await send('POST', 'workers/blueprint/preview', {
                markdown: md,
                sprite_image_base64: st.spriteB64 || undefined,
                sprite_filename: st.spriteName || undefined,
              });
              stEl.textContent = res.valid ? 'Blueprint validated.' : 'Fix the errors below before hiring.';
              renderPrev(res);
            } catch (e) {
              stEl.textContent = e.message;
            }
          };
          el.querySelector('#cw-load-example').addEventListener('click', () => {
            mdArea.value = tplData.markdown || '';
            mdArea.closest('form').classList.add('dirty');
            runPreview();
          });
          el.querySelector('#cw-validate-btn').addEventListener('click', runPreview);
          mdInput.addEventListener('change', () => {
            const f = mdInput.files && mdInput.files[0];
            if (!f) return;
            const reader = new FileReader();
            reader.onload = () => {
              mdArea.value = String(reader.result || '');
              mdArea.closest('form').classList.add('dirty');
              runPreview();
            };
            reader.readAsText(f);
          });
          spInput.addEventListener('change', () => {
            const f = spInput.files && spInput.files[0];
            if (!f) { st.spriteB64 = null; st.spriteName = null; return; }
            st.spriteName = f.name;
            const reader = new FileReader();
            reader.onload = () => {
              st.spriteB64 = String(reader.result || '');
              spPrev.innerHTML = `<img class="cw-thumb" src="${esc(st.spriteB64)}" alt="${esc(f.name)}"/><div class="t"><b class="s">${esc(f.name)}</b><div class="m s">${Math.max(1, Math.round(f.size / 1024))} KB</div></div><button type="button" class="b pl" id="cw-clear-sp">Clear</button>`;
              spPrev.querySelector('#cw-clear-sp').addEventListener('click', () => {
                st.spriteB64 = null; st.spriteName = null; spInput.value = '';
                spPrev.innerHTML = '<span class="m s">Image cleared. Layered sprite fallback will be used.</span>';
                if (mdArea.value.trim()) runPreview();
              });
              if (mdArea.value.trim()) runPreview();
            };
            reader.readAsDataURL(f);
          });
        },
      }
    );
  };
  forms.customWorker = async (v, f) => {
    const st = S.cache['cw:state'] || {};
    const b = f.querySelector('[type=submit]');
    b.textContent = 'Creating worker…';
    try {
      const res = await send('POST', 'workers/custom', {
        markdown: String(v.markdown || ''),
        sprite_image_base64: st.spriteB64 || undefined,
        sprite_filename: st.spriteName || undefined,
      });
      closeDialog();
      const empId = res.employee_id;
      const empName = (res.worker_card && res.worker_card.identity && res.worker_card.identity.display_name) || empId;
      await changed(`${empName} was created and hired.`);
      if (empId) go('people/' + enc(empId));
    } finally {
      b.textContent = 'Create & hire worker';
    }
  };
  forms.find = async (v, f) => { const [d, p] = v.job.split('||'); const b = f.querySelector('[type=submit]'); b.textContent = 'Looking'; const pay = { count: Number(v.count), focus_notes: v.focus.trim() }; if (d) pay.department_id = d; if (p) pay.position_id = p; try { await send('POST', 'recruiting/generate-candidates', pay); f.classList.remove('dirty'); await changed('Here’s who we found.'); } finally { b.textContent = 'Find more people'; } };
  acts.hire = async (id) => { const c = items('candidates', 'candidates').find((x) => x.id === id); await send('POST', `recruiting/candidates/${enc(id)}/hire`, {}); await changed(c.display_name + ' is hired.'); };
  acts.pass = async (id) => { await send('POST', `recruiting/candidates/${enc(id)}/dismiss`, {}); await changed('Passed.'); };
  acts.cand = (id) => { go('settings/advanced/hiring'); setTimeout(() => { const el = document.querySelector(`[data-candidate-id="${CSS.escape(id)}"] button`); if (el) el.click(); }, 500); };
  acts.fillAll = (n) => confirm(n === '1' ? 'Fill the empty top job?' : `Fill all ${n} top jobs?`, 'Your AI picks the best person for each and hires them. This uses real AI money, within your limits.', 'Hire them', async () => { await send('POST', 'recruiting/quick-hire-all', {}); closeDialog(); await changed('Every department has someone in charge.'); });
  acts.fillAllOpen = (n) => confirm(`Fill all ${n} open position${n === '1' ? '' : 's'}?`, 'Fills every vacant department head and team seat across your departments, activates closed departments, and certifies onboarding so everyone is immediately ready to work.', 'Fill all open positions', async () => {
    const r = await send('POST', 'recruiting/fill-all-open-positions', { include_heads: true, include_dormant: true, use_ai: true, auto_certify_onboarding: true });
    closeDialog();
    await changed(r.detail || 'All open positions filled.');
  });
  acts.fillDeptOpen = (arg) => {
    const [did, n] = arg.split('|');
    confirm(`Fill ${n} open seat${n === '1' ? '' : 's'} in ${deptName(did)}?`, 'Hires for every vacant seat in this department and certifies onboarding automatically.', 'Fill seats', async () => {
      const r = await send('POST', 'recruiting/fill-all-open-positions', { department_id: did, include_heads: true, include_dormant: true, use_ai: true, auto_certify_onboarding: true });
      closeDialog();
      await changed(r.detail || `Filled open seats in ${deptName(did)}.`);
    });
  };
  acts.certifyEmp = async (id) => {
    const r = await send('POST', `employees/${enc(id)}/certify-training`, {});
    forget(id);
    await changed(`Completed & certified ${plural(r.certified_count || 0, 'training lesson')}.`);
  };
  acts.byHand = () => { const o = S.d.openings || {}; const jobs = (o.vacant_openings || []).concat(o.all_positions || []); const m = new Map(jobs.map((x) => [x.position_id, `${x.title}, ${x.department_name}`])); dialog(`${dlgHead('Add a human or AI person manually')}<form data-form="byHand"><div class="g half">${fld('Name', 'name', { req: true })}${fld('Type', 'employee_type', { opts: [['ai', 'AI employee'], ['human', 'Human employee']], v: 'ai' })}</div>${fld('Existing job', 'pos', { opts: [...m] })}<div class="g half">${fld('Or custom title (optional)', 'custom_title', { ph: 'e.g. Director of UX and Design' })}${fld('Experience', 'level', { opts: [['junior', 'Junior'], ['mid', 'Mid-level'], ['senior', 'Senior'], ['executive', 'Executive']], v: 'mid' })}</div>${fld('What have they done before?', 'bg', { lines: 2, req: true })}<label class="fl" style="gap:8px;margin-top:12px;cursor:pointer"><input type="checkbox" name="assign_as_head"/><span>Put them in charge of the department</span></label>${dlgFoot('Hire them')}</form>`); };
  forms.byHand = async (v) => { const deptId = String(v.pos || '').split(':')[0]; const posId = (v.custom_title || '').trim() && deptId ? `${deptId}:${v.custom_title.trim()}` : v.pos; const prefix = v.employee_type === 'human' ? 'human-' : ''; await send('POST', 'employees', { id: prefix + slug(v.name), display_name: v.name.trim(), position_id: posId, background: v.bg.trim(), employee_type: v.employee_type || 'ai', ensure_position: true, assign_position: true, assign_as_head: Boolean(v.assign_as_head), attributes: { seniority: v.level } }); closeDialog(); await changed(v.name + ' is hired.'); };

  global.FSAppData = { needs, index, firstOpen, spent, who, deptName, depts, dept, staff, person, projName, policy, ruleLine, ruleChanges, items, sessions, doing, eventWords, isOpen, slug, redraw, projOpts, peopleOpts };
})(window);
