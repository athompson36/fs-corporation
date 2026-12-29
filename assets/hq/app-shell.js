/* FS-Corporation: the owner's app shell.
 * Five places (Today, Office, Projects, People, Money) plus Settings, drawn from the same
 * persisted API data as the detailed panels. This file holds the frame: data loading, page
 * switching, dialogs and shared building blocks. The pages themselves are in app-pages.js.
 * It never invents state: a value that is missing from the API is left out or said to be missing.
 */
(function (global) {
  'use strict';

  const ICONS = {
    today: '<rect x="4" y="4" width="16" height="16" rx="4"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
    office: '<path d="M4 21V5l8-2v18M12 9l8 2v10M3 21h18M8 8v.01M8 12v.01M8 16v.01M16 15v.01"/>',
    projects: '<path d="M3 6h6l2 2h10v11H3z"/>',
    people: '<circle cx="9" cy="8" r="3.5"/><path d="M3 20c0-4 3-6 6-6s6 2 6 6M16 5a3.5 3.5 0 0 1 0 6.5M21 20c0-3-1.5-5-4-5.7"/>',
    money: '<rect x="3" y="6" width="18" height="13" rx="3"/><path d="M3 11h18"/>',
    settings: '<circle cx="12" cy="12" r="3.5"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2 2M16.4 16.4l2 2M5.6 18.4l2-2M16.4 7.6l2-2"/>',
    q: '<path d="M4 5h16v11H9l-5 4z"/>', doc: '<path d="M6 3h9l4 4v14H6zM9 12h6M9 16h6"/>',
    idea: '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 11h7A6 6 0 0 0 12 3"/>',
    up: '<path d="M12 19V5M6 11l6-6 6 6"/>', room: '<path d="M4 20V4h16v16zM4 12h7M11 4v5M11 20v-4"/>',
    chev: '<path d="m9 6 6 6-6 6"/>', down: '<path d="m6 9 6 6 6-6"/>', back: '<path d="m15 6-6 6 6 6"/>',
    plus: '<path d="M12 5v14M5 12h14"/>', minus: '<path d="M5 12h14"/>',
    find: '<circle cx="11" cy="11" r="6"/><path d="m20 20-4-4"/>', check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    clock: '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l3 2"/>', x: '<path d="M6 6l12 12M18 6 6 18"/>',
    news: '<path d="M4 5h13v14H6a2 2 0 0 1-2-2zM17 9h3v8a2 2 0 0 1-2 2M7.5 9h6M7.5 13h6"/>',
    chip: '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3"/>',
    web: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 9h18"/>',
    phone: '<rect x="7" y="3" width="10" height="18" rx="2.5"/><path d="M11 18h2"/>',
    flag: '<path d="M6 21V4h11l-2 4 2 4H6"/>',
    box: '<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9"/>',
    lock: '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    unlock: '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V7a4 4 0 0 1 7.4-2"/>',
    chart: '<path d="M4 19h16M7 15l4-4 3 3 5-6"/>',
    vol: '<path d="M11 5 6 9H3v6h3l5 4zM15.5 8.5a5 5 0 0 1 0 7M18.5 6a8.5 8.5 0 0 1 0 12"/>',
    mute: '<path d="M11 5 6 9H3v6h3l5 4zM22 9l-6 6M16 9l6 6"/>',
  };
  const PLACES = ['today', 'office', 'projects', 'people', 'money', 'settings'];

  // ---------------------------------------------------------------- words
  const esc = (v) => String(v == null ? '' : v).replace(/[&<>"']/g, (c) => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const cap = (s) => (s ? s[0].toUpperCase() + s.slice(1) : '');
  const words = (id) => cap(String(id || '').replace(/[-_]+/g, ' ').trim());
  const title = (id) => String(id || '').replace(/[-_]+/g, ' ').trim().replace(/(^|\s)\S/g, (c) => c.toUpperCase());
  const plural = (n, one, many) => n + ' ' + (n === 1 ? one : (many || one + 's'));
  function usd(cents, round) {
    const n = Number(cents);
    if (cents == null || !Number.isFinite(n)) return 'Not known';
    const whole = round && n % 100 === 0;
    return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', minimumFractionDigits: whole ? 0 : 2 })
      .format(n / 100).replace('-', '−');
  }
  function day(iso, year) {
    const d = new Date(iso);
    if (!iso || Number.isNaN(d.getTime())) return '';
    // A time of exactly midnight UTC is a calendar date, so don't let the viewer's time zone move it a day.
    const utc = /T00:00(:00(\.0+)?)?(Z|\+00:00)$/.test(iso instanceof Date ? iso.toISOString() : String(iso)) ? { timeZone: 'UTC' } : {};
    return d.toLocaleDateString('en-US', Object.assign({ month: 'long', day: 'numeric' }, utc,
      year || d.getFullYear() !== new Date().getFullYear() ? { year: 'numeric' } : {}));
  }
  function clock(iso) {
    const d = new Date(iso);
    if (!iso || Number.isNaN(d.getTime())) return '';
    return d.toDateString() === new Date().toDateString()
      ? d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' }) : day(iso);
  }
  function ago(iso) {
    const s = (Date.now() - new Date(iso).getTime()) / 1000;
    if (!iso || !Number.isFinite(s)) return '';
    if (s < 90) return 'just now';
    if (s < 5400) return plural(Math.round(s / 60), 'minute') + ' ago';
    if (s < 129600) return plural(Math.round(s / 3600), 'hour') + ' ago';
    return 'on ' + day(iso);
  }

  // ---------------------------------------------------------------- building blocks (HTML strings, always escaped by the caller)
  const ic = (n, s) => `<svg class="i" aria-hidden="true" style="width:${s || 22}px;height:${s || 22}px" viewBox="0 0 24 24">${ICONS[n] || ''}</svg>`;
  function btn(label, o) {
    const p = o || {};
    const locked = p.scope && !can(p.scope);
    const attrs = [
      p.submit ? 'type="submit"' : 'type="button"',
      `class="b ${p.c || ''}"`,
      p.act ? `data-act="${esc(p.act)}"` : '', p.arg != null ? `data-arg="${esc(p.arg)}"` : '',
      p.go ? `data-go="${esc(p.go)}"` : '', p.aria ? `aria-label="${esc(p.aria)}"` : '',
      p.off || locked ? 'disabled' : '', locked ? 'title="This sign-in can look but not change this."' : '',
    ].join(' ');
    return `<button ${attrs}>${p.i ? ic(p.i, 18) : ''}${esc(label)}</button>`;
  }
  const seg = (items, on) => `<div class="seg" role="tablist">${items.map((x) => (
    `<button type="button" role="tab" aria-selected="${x[0] === on}" class="${x[0] === on ? 'on' : ''}" ${x[2] ? `data-act="${esc(x[2])}" data-arg="${esc(x[0])}"` : `data-go="${esc(x[0])}"`}>${esc(x[1])}</button>`)).join('')}</div>`;
  const hd = (t, s, r, back) => `${back ? `<button type="button" class="bk" data-go="${esc(back[0])}">${ic('back', 18)}${esc(back[1])}</button>` : ''}<div class="hd"><div><h1 tabindex="-1">${esc(t)}</h1>${s ? `<p class="m">${esc(s)}</p>` : ''}</div>${r ? `<div class="r">${r}</div>` : ''}</div>`;
  const ico = (n, c) => `<span class="ico ${c || ''}">${ic(n)}</span>`;
  /** One list line. t and s are plain text; left and right are ready HTML. go makes the whole line open a page. */
  function row(left, t, s, right, o) {
    const p = o || {};
    const inner = `${left || ''}<div class="t"><b>${esc(t)}</b>${s ? `<div class="m s">${esc(s)}</div>` : ''}${p.under || ''}</div>${right || ''}`;
    if (p.go || p.act) {
      return `<button type="button" class="row ${p.c || ''}" ${p.go ? `data-go="${esc(p.go)}"` : `data-act="${esc(p.act)}" data-arg="${esc(p.arg)}"`}>${inner}<span class="m go">${ic('chev', 20)}</span></button>`;
    }
    return `<div class="row ${p.c || ''}">${inner}</div>`;
  }
  const list = (...rows) => `<div class="card list">${rows.join('')}</div>`;
  const card = (html, c) => `<div class="card ${c || ''}">${html}</div>`;
  const col = (...x) => `<div class="col">${x.filter(Boolean).join('')}</div>`;
  const two = (a, b, c) => `<div class="g two ${c || ''}">${a}${b}</div>`;
  const sec = (t, r) => `<div class="sb sec"><h2>${esc(t)}</h2>${r ? `<span class="m s">${r}</span>` : ''}</div>`;
  const kv = (a, b, c) => `<div class="kv"><span class="m">${esc(a)}</span><span class="${c || 'v'}">${esc(b)}</span></div>`;
  const kvh = (a, html) => `<div class="kv"><span class="m">${esc(a)}</span><span>${html}</span></div>`;
  const link = (label, o) => `<button type="button" class="lk" ${o.go ? `data-go="${esc(o.go)}"` : `data-act="${esc(o.act)}" data-arg="${esc(o.arg == null ? '' : o.arg)}"`} ${o.scope && !can(o.scope) ? 'disabled' : ''}>${esc(label)}</button>`;
  const pill = (t, c) => `<span class="pill ${c || ''}">${esc(t)}</span>`;
  const num = (t) => `<span class="n">${esc(t)}</span>`;
  const bar = (p) => {
    const w = Math.max(0, Math.min(100, Number(p) || 0));
    return `<div class="bar" role="img" aria-label="${Math.round(w)}%"><i class="${w >= 90 ? 'y' : ''}" style="width:${w}%"></i></div>`;
  };
  const empty = (t, s, action) => card(`<h2>${esc(t)}</h2><p class="m s">${esc(s)}</p>${action || ''}`, 'empty');
  /** A labelled form field. */
  function fld(label, name, o) {
    const p = o || {};
    const v = p.v == null ? '' : p.v;
    const at = `name="${esc(name)}" ${p.req ? 'required' : ''} ${p.ph ? `placeholder="${esc(p.ph)}"` : ''} ${p.off ? 'disabled' : ''}`;
    let input;
    if (p.opts) input = `<select ${at}>${p.opts.map((x) => `<option value="${esc(x[0])}" ${String(x[0]) === String(v) ? 'selected' : ''}>${esc(x[1])}</option>`).join('')}</select>`;
    else if (p.lines) input = `<textarea ${at} rows="${p.lines}">${esc(v)}</textarea>`;
    else input = `<input ${at} type="${p.type || 'text'}" ${p.min != null ? `min="${p.min}"` : ''} ${p.step ? `step="${p.step}"` : ''} value="${esc(v)}"/>`;
    return `<label class="fld"><span class="lb">${esc(label)}</span>${p.pre ? `<span class="pre">${esc(p.pre)}</span>` : ''}${input}${p.help ? `<span class="m s">${esc(p.help)}</span>` : ''}</label>`;
  }
  /** Portraits are SVG elements, so pages leave a slot and the shell fills it after drawing. */
  const face = (person, size) => {
    const id = person && (person.id || person.employee_id);
    faces.set(id, person);
    return `<span class="face" data-face="${esc(id)}" data-size="${size || 44}" style="width:${size || 44}px;height:${size || 44}px"></span>`;
  };
  const faces = new Map();
  function fillFaces(root) {
    root.querySelectorAll('[data-face]').forEach((el) => {
      const p = faces.get(el.getAttribute('data-face'));
      if (!p || !global.FSWorldSprites || el.firstChild) return;
      el.appendChild(global.FSWorldSprites.renderPortraitSvg(
        { employee_id: p.id || p.employee_id, display_name: p.display_name, sprite: p.sprite || null },
        { size: Number(el.getAttribute('data-size')) * 1.02, reducedMotion: true }));
    });
  }

  // ---------------------------------------------------------------- data
  const S = { d: {}, failed: {}, scopes: new Set(), loaded: false, route: [], cache: {} };
  const SOURCES = {
    session: 'session', authMode: 'auth/mode', company: 'company', conn: 'company/api-connection', hq: 'headquarters',
    decisions: 'decisions/inbox', inbox: 'owner-inbox', gov: 'governance', consultant: 'consultant-proposals',
    projects: 'projects', repos: 'local-repos', org: 'org', packs: 'industry-packs', divisions: 'divisions',
    scorecard: 'scorecard', objectives: 'objectives', metrics: 'metrics/office', people: 'hr/development', promotions: 'promotions?status=pending',
    staffing: 'staffing-proposals?status=pending', cross: 'cross-department-requests', briefs: 'impact-briefs',
    signals: 'signals?limit=30', feeds: 'feeds', finance: 'finance/summary', invoices: 'finance/invoices',
    bills: 'finance/provider-invoices', adjustments: 'finance/adjustments', periods: 'finance/budget-periods',
    costs: 'finance/billed-costs', usage: 'model-usage?limit=30', profiles: 'model-profiles', roles: 'model-assignments',
    activity: 'activity', openings: 'recruiting/openings', candidates: 'recruiting/candidates',
    remote: 'remote-access', hosts: 'worker-hosts', secrets: 'settings/secrets-status', workers: 'workers/status',
    github: 'github/status', push: 'push/status', ota: 'ota/status', health: 'health', dash: 'dashboard',
    headInbox: 'inbox/head',
    locks: 'projects/locks',
    investments: 'investments/overview',
  };
  // `headers` is the sign-in the page's own script keeps; read it fresh so signing in or out takes effect.
  const auth = () => { try { return headers || {}; } catch (_) { return {}; } }; // eslint-disable-line no-undef

  function explain(status, detail) {
    if (status === 401) return 'You are signed out. Sign in and try again.';
    if (status === 403) return detail && !/scope/i.test(detail) ? detail : 'This sign-in can look but not change this.';
    if (Array.isArray(detail)) return detail.map((x) => x.msg || '').join('. ');
    return detail || 'That didn’t work. Try again.';
  }
  async function get(path) {
    const res = await fetch('/api/v1/' + path, { headers: auth(), credentials: 'same-origin' });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw Object.assign(new Error(explain(res.status, body.detail)), { status: res.status });
    return body;
  }
  async function send(method, path, payload) {
    const res = await fetch('/api/v1/' + path, {
      method,
      credentials: 'same-origin',
      headers: Object.assign({
        'Content-Type': 'application/json',
        'Idempotency-Key': 'desk-app-' + Date.now() + '-' + Math.random().toString(36).slice(2, 9),
      }, auth()),
      body: JSON.stringify({ payload: payload || {} }),
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw Object.assign(new Error(explain(res.status, body.detail)), { status: res.status });
    return body.result || body;
  }
  const can = (scope) => S.scopes.has('*') || S.scopes.has(scope);

  // The server allows a limited number of requests a minute, so each page asks only for what it shows.
  const GROUPS = {
    base: ['session', 'authMode', 'company', 'conn', 'hq', 'decisions', 'inbox', 'gov', 'consultant', 'projects', 'locks', 'org', 'people', 'promotions', 'finance', 'activity', 'dash', 'health', 'profiles', 'ota'],
    projects: ['repos', 'scorecard', 'objectives', 'metrics', 'cross', 'briefs', 'signals', 'feeds', 'locks'],
    people: ['staffing', 'openings', 'candidates', 'packs', 'divisions', 'headInbox'],
    money: ['invoices', 'bills', 'adjustments', 'periods', 'costs', 'usage', 'investments'],
    settings: ['remote', 'hosts', 'roles', 'feeds', 'secrets', 'workers', 'github', 'push', 'ota'],
  };
  const have = {};
  const groupOf = (place) => (GROUPS[place] ? place : 'base');
  let loading = null; let again = false; let panelsStale = false;
  async function fetchGroup(name) {
    await Promise.all(GROUPS[name].map(async (k) => {
      try { S.d[k] = await get(SOURCES[k]); delete S.failed[k]; } catch (e) { S.failed[k] = e; delete S.d[k]; }
    }));
    if (name !== 'base') {
      const first = !have[name];
      have[name] = Date.now();
      if (first && S.loaded && groupOf(S.route[0]) === name) draw(true); // don't wait for the rest
      return;
    }
    S.scopes = new Set((S.d.session && S.d.session.scopes) || []);
    const p = S.d.finance && S.d.finance.open_budget_period;
    const details = {}; const ladders = {}; let month = null;
    const jobs = ((S.d.projects || {}).projects || []).slice(0, 24).map(async (x) => {
      try { details[x.id] = await get('projects/' + encodeURIComponent(x.id)); } catch (_) { /* shown without progress */ }
    }).concat(((S.d.promotions || {}).items || []).slice(0, 12).map(async (x) => {
      try { ladders[x.employee_id] = await get('employees/' + encodeURIComponent(x.employee_id) + '/ladder'); } catch (_) { /* levels left out */ }
    }));
    if (p) {
      jobs.push((async () => {
        try { month = await get('scorecard?period_start=' + encodeURIComponent(p.period_start) + '&period_end=' + encodeURIComponent(p.period_end)); } catch (_) { /* the page says the figure is missing */ }
      })());
    }
    await Promise.all(jobs);
    Object.assign(S, { details, ladders, loaded: true });
    S.d.month = month;
    have.base = Date.now();
  }
  async function refresh() {
    if (loading) { again = true; return loading; }
    const extra = groupOf(S.route[0]);
    loading = Promise.all(['base'].concat(extra === 'base' ? [] : [extra]).map(fetchGroup));
    try { await loading; } finally { loading = null; }
    draw(true);
    if (again) { again = false; return refresh(); }
    return undefined;
  }
  /** Reload the detailed panels, but only when one of them is about to be shown. */
  function freshPanels() {
    if (!panelsStale) return;
    panelsStale = false;
    try { load(); } catch (_) { /* detailed panels not ready yet */ } // eslint-disable-line no-undef
  }

  // ---------------------------------------------------------------- frame
  let root; let main; let attic; let toastTimer;
  const pages = {}; const acts = {}; const forms = {}; const tools = {};

  function frame() {
    root = document.createElement('div');
    root.id = 'fs-app';
    root.innerHTML = `
      <a class="skip" href="#fs-main">Skip to the page</a>
      <header class="top">
        <button type="button" class="home" data-go="today" aria-label="Go to Today"><span class="logo">${ic('office', 20)}</span><b>FS-Corporation</b></button>
        <span class="st" id="fs-state" role="status"></span>
        <div class="find"><label class="in f">${ic('find')}<input id="fs-find" type="search" placeholder="Find anything" autocomplete="off" aria-label="Find anything"/></label><div id="fs-found" hidden></div></div>
        <span id="fs-ota"></span>
        <span id="fs-pause"></span>
        <button type="button" class="b ok" data-go="projects/new">New project</button>
      </header>
      <nav class="rail" aria-label="Places">${PLACES.map((k) => `<button type="button" data-go="${k}" data-place="${k}">${ic(k)}<span>${cap(k)}</span></button>`).join('')}</nav>
      <main id="fs-main"></main>
      <div id="fs-dialog" hidden></div>
      <div id="fs-toast" role="status" aria-live="polite" hidden></div>`;
    document.body.appendChild(root);
    main = root.querySelector('#fs-main');
    // The detailed panels stay in the page, out of sight, until a page asks for one.
    attic = document.querySelector('.shell');
    attic.classList.add('fs-attic');
    document.body.classList.add('fs-on');
  }

  function drawFrame() {
    const on = S.route[0] || 'today';
    root.querySelectorAll('[data-place]').forEach((b) => {
      const active = b.getAttribute('data-place') === on;
      b.classList.toggle('on', active);
      if (active) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
      const old = b.querySelector('.bdg');
      if (old) old.remove();
      const n = b.getAttribute('data-place') === 'today' && S.loaded && global.FSAppData ? global.FSAppData.needs().length : 0;
      if (n) b.insertAdjacentHTML('afterbegin', `<span class="bdg" aria-label="${n} waiting">${n}</span>`);
    });
    const paused = isPaused();
    const st = root.querySelector('#fs-state');
    const signedOut = S.failed.session && S.failed.session.status === 401;
    const notOpen = S.loaded && global.FSAppData && global.FSAppData.firstOpen();
    st.innerHTML = !S.loaded ? '' : signedOut ? '<i class="dot off"></i>Signed out'
      : S.failed.company ? '<i class="dot off"></i>Can’t reach the company'
        : paused ? '<i class="dot red"></i>Paused' : notOpen ? '<i class="dot off"></i>Not open yet' : '<i class="dot"></i>Open for business';
    const ota = S.d.ota;
    root.querySelector('#fs-ota').innerHTML = (ota && ota.update_available && ota.latest_version)
      ? btn('Update v' + ota.latest_version, { c: 'ok', i: 'up', go: 'settings/advanced/updates' }) : '';
    root.querySelector('#fs-pause').innerHTML = !S.d.company ? '' : paused
      ? btn('Open again', { c: 'pri', act: 'resume', scope: 'company.resume' })
      : btn('Pause the company', { c: 'stop', act: 'pause', scope: 'company.pause' });
  }
  const isPaused = () => {
    const p = S.d.company && S.d.company.paused;
    return p === true || p === 'true';
  };

  // Detailed panels: borrowed by a page or dialog, returned to where they were when that container closes.
  const lent = [];
  function mount(host, ids) {
    freshPanels();
    ids.forEach((id) => {
      const el = document.getElementById(id);
      if (!el) return;
      const existing = lent.find((entry) => entry[0] === el);
      if (existing) {
        existing[2] = host;
        host.appendChild(el);
        el.classList.add('fs-lent');
        return;
      }
      const mark = document.createComment(id);
      el.parentNode.insertBefore(mark, el);
      host.appendChild(el);
      el.classList.add('fs-lent');
      lent.push([el, mark, host]);
    });
  }
  function giveBack(scopeHost) {
    for (let i = lent.length - 1; i >= 0; i -= 1) {
      const [el, mark, host] = lent[i];
      if (scopeHost && host !== scopeHost && !scopeHost.contains(host)) continue;
      lent.splice(i, 1);
      el.classList.remove('fs-lent');
      if (mark && mark.parentNode) {
        mark.parentNode.insertBefore(el, mark);
        mark.remove();
      }
    }
  }

  function draw(keep) {
    drawFrame();
    // A redraw must not wipe something the owner is typing.
    if (keep && main.contains(document.activeElement) && /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) return;
    if (keep && main.querySelector('form.dirty')) return;
    const [place, ...rest] = S.route;
    const page = pages[place] || pages.today;
    const top = main.scrollTop;
    if (keep && page.live && main.dataset.at === S.route.join('/')) { page.live(main, ...rest); return; }
    giveBack(main);
    main.className = 'at-' + place;
    main.dataset.at = S.route.join('/');
    if (!S.loaded || (!have[groupOf(place)] && have[groupOf(place)] !== 0)) {
      delete main.dataset.at; // so the page itself is drawn once the data is here
      main.innerHTML = `<div class="hd"><div><h1>One moment</h1><p class="m">Getting the latest from the company.</p></div></div>`;
      return;
    }
    if (S.failed.session && S.failed.session.status === 401) {
      delete main.dataset.at;
      main.innerHTML = '';
      pages.signin(main);
      return;
    }
    if (S.failed.company) {
      main.innerHTML = hd('Can’t reach the company', 'It may be starting up, or this computer is offline.') + `<div class="fl">${btn('Try again', { c: 'pri', act: 'reload' })}</div>`;
      return;
    }
    const out = page(main, ...rest);
    if (typeof out === 'string') main.innerHTML = out;
    if (page.after) page.after(main, ...rest);
    fillFaces(main);
    main.scrollTop = keep ? top : 0;
  }

  function go(path) {
    if (location.hash === '#/' + path) route(); else location.hash = '#/' + path;
  }
  function route() {
    const h = location.hash;
    // Older links such as #budget still open the right place.
    // Every address the earlier desk used, so saved links still land on the right page.
    const old = {
      '#desk': 'today', '#decisions': 'today', '#consultant': 'settings/advanced/consultant', '#hq': 'office', '#status': 'settings/system', '#governance': 'settings/rules',
      '#scorecard': 'projects/goals', '#projects': 'projects', '#cross-department': 'projects', '#corporate-upgrades': 'settings/advanced/upgrades', '#people': 'people',
      '#recruiting-office': 'people/hire', '#departments': 'people/departments', '#head-inbox': 'settings/advanced/inbox', '#budget': 'money', '#intelligence': 'projects/news',
      '#diagnostics': 'settings/system', '#activity': 'settings/advanced/history', '#pairing': 'settings/phones', '#agent-routing': 'settings', '#settings': 'settings/advanced/system',
      '#ota-updates-panel': 'settings/advanced/updates', '#repository-work': 'settings/advanced/repos', '#office-metrics': 'settings/advanced/metrics',
    }[h];
    if (h && !h.startsWith('#/') && !old) return;
    S.route = (old || h.slice(2) || 'today').split('/').map(decodeURIComponent);
    if (!pages[S.route[0]]) S.route = ['today'];
    closeDialog();
    hideFound();
    draw(false);
    const g = groupOf(S.route[0]);
    if (S.loaded && (!have[g] || Date.now() - have[g] > 20000 || !have.base)) refresh();
    const h1 = main.querySelector('h1');
    if (h1 && S.loaded) h1.focus({ preventScroll: true });
  }

  // ---------------------------------------------------------------- dialogs and messages
  let opener; let lastFollow = Date.now();
  function dialog(html, o) {
    const p = o || {};
    const host = root.querySelector('#fs-dialog');
    if (host.hidden) opener = document.activeElement;
    host.hidden = false;
    host.innerHTML = `<div class="dlg ${p.wide ? 'wide' : ''}" role="dialog" aria-modal="true" aria-labelledby="fs-dlg-t">${html}</div>`;
    fillFaces(host);
    if (p.after) p.after(host.firstChild);
    const first = host.querySelector('input:not([type=hidden]),textarea,select,button');
    if (first) first.focus();
    return host.firstChild;
  }
  function closeDialog() {
    const host = root.querySelector('#fs-dialog');
    if (host.hidden) return;
    giveBack(host);
    host.hidden = true;
    host.innerHTML = '';
    if (opener && document.contains(opener)) opener.focus();
  }
  const dlgHead = (t, s) => `<h3 id="fs-dlg-t">${esc(t)}</h3>${s ? `<p class="m">${esc(s)}</p>` : ''}`;
  const dlgFoot = (label, o) => `<p class="err" role="alert"></p><div class="fl end">${btn((o && o.no) || 'Cancel', { act: 'close' })}${btn(label, Object.assign({ c: 'pri', submit: true }, o || {}))}</div>`;
  /** Ask before anything that is hard to take back. */
  function confirm(t, s, yes, run, o) {
    const p = o || {};
    const el = dialog(`${dlgHead(t, s)}<form data-form="confirm">${p.reason ? fld(p.reason, 'reason', { lines: 3, req: true }) : ''}${dlgFoot(yes, { c: p.danger ? 'red' : 'pri', no: p.no })}</form>`);
    el.querySelector('form').onrun = run;
  }
  forms.confirm = (v, form) => form.onrun(v);

  function toast(t) {
    const el = root.querySelector('#fs-toast');
    el.textContent = t;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, 5000);
  }
  /** After a change: refresh both this app and the detailed panels, which share the same data. */
  async function changed(message) {
    if (message) toast(message);
    main.querySelectorAll('form.dirty').forEach((f) => f.classList.remove('dirty'));
    panelsStale = true;
    Object.keys(have).forEach((k) => { have[k] = 0; });
    await refresh();
  }

  // ---------------------------------------------------------------- find
  function hideFound() {
    const box = root.querySelector('#fs-found');
    box.hidden = true;
    root.querySelector('#fs-find').value = '';
  }
  function showFound(q) {
    const box = root.querySelector('#fs-found');
    const s = q.trim().toLowerCase();
    if (!s) { box.hidden = true; return; }
    const hits = global.FSAppData.index().filter((x) => (x[1] + ' ' + x[2]).toLowerCase().includes(s)).slice(0, 8);
    box.hidden = false;
    box.innerHTML = hits.length ? hits.map((x) => `<button type="button" data-go="${esc(x[0])}"><b>${esc(x[1])}</b><span class="m s">${esc(x[2])}</span></button>`).join('')
      : `<p class="m s">Nothing called “${esc(q.trim())}”.</p>`;
  }

  // ---------------------------------------------------------------- events
  async function run(el, fn) {
    const busy = el.querySelector ? el.querySelector('button[type=submit]') || el : el;
    if (busy.dataset && busy.dataset.busy) return;
    if (busy.dataset) busy.dataset.busy = '1';
    const err = el.closest && (el.closest('form') || el.closest('.dlg') || main).querySelector('.err');
    if (err) err.textContent = '';
    try { await fn(); } catch (e) {
      if (err) err.textContent = e.message; else toast(e.message);
    } finally { if (busy.dataset) delete busy.dataset.busy; }
  }
  function bind() {
    root.addEventListener('click', (ev) => {
      if (ev.target.id === 'fs-dialog') { closeDialog(); return; }
      const el = ev.target.closest('[data-act],[data-go]');
      if (!el || el.disabled) return;
      if (el.closest('.fs-lent')) return;
      if (el.dataset.go) { go(el.dataset.go); return; }
      const fn = acts[el.dataset.act];
      if (fn) run(el, () => fn(el.dataset.arg, el));
    });
    root.addEventListener('submit', (ev) => {
      const f = ev.target.closest('form[data-form]');
      if (!f) return;
      ev.preventDefault();
      const v = Object.fromEntries(new FormData(f).entries());
      run(f, () => forms[f.dataset.form](v, f));
    });
    root.addEventListener('input', (ev) => {
      if (ev.target.id === 'fs-find') { showFound(ev.target.value); return; }
      const f = ev.target.closest('form[data-form]');
      if (f) f.classList.add('dirty');
    });
    root.addEventListener('change', (ev) => {
      const el = ev.target.closest('[data-change]');
      if (el) run(el, () => acts[el.dataset.change](el.dataset.arg, el));
    });
    document.addEventListener('keydown', (ev) => {
      const host = root.querySelector('#fs-dialog');
      if (ev.key === 'Escape') { hideFound(); closeDialog(); }
      if (ev.key === 'Tab' && !host.hidden) {
        const f = [...host.querySelectorAll('button,input,select,textarea,a[href]')].filter((x) => !x.disabled && x.offsetParent);
        if (!f.length) return;
        const last = f[f.length - 1];
        if (ev.shiftKey && document.activeElement === f[0]) { ev.preventDefault(); last.focus(); } else if (!ev.shiftKey && document.activeElement === last) { ev.preventDefault(); f[0].focus(); }
      }
    });
    root.addEventListener('focusout', (ev) => {
      const f = root.querySelector('.find');
      if (f.contains(ev.target) && !f.contains(ev.relatedTarget)) root.querySelector('#fs-found').hidden = true;
    });
    window.addEventListener('hashchange', route);
    window.addEventListener('fs-desk-loaded', () => {
      // The detailed panels reload after their own changes. Follow them, but not more than every few seconds.
      panelsStale = false;
      Object.keys(have).forEach((k) => { have[k] = Math.min(have[k], Date.now() - 20000); });
      if (S.failed.session || Date.now() - lastFollow > 12000) { lastFollow = Date.now(); refresh(); }
    });
  }

  acts.close = () => closeDialog();
  acts.reload = () => refresh();
  acts.pause = () => confirm('Pause the company?', 'No new work starts until you open it again. Work already under way may still finish.',
    'Pause the company', async () => { await send('POST', 'company/pause'); closeDialog(); await changed('The company is paused.'); }, { danger: true, no: 'Keep going' });
  acts.resume = async () => { await send('POST', 'company/resume'); await changed('The company is open again.'); };

  async function downloadText(path, fallbackName) {
    const res = await fetch('/api/v1/' + path, { headers: auth(), credentials: 'same-origin' });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw Object.assign(new Error(explain(res.status, body.detail)), { status: res.status });
    }
    const text = await res.text();
    const blob = new Blob([text], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = fallbackName || 'worker-blueprint.md';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
    return text;
  }

  function start() {
    if (global.FSWorldSprites && global.FSWorldSprites.setAuthHeadersProvider) {
      global.FSWorldSprites.setAuthHeadersProvider(auth);
    }
    frame();
    bind();
    route();
    refresh();
    setInterval(async () => {
      if (document.hidden || !S.loaded) return;
      try { S.d.activity = await get('activity'); drawFrame(); } catch (_) { /* next time */ }
    }, 15000);
  }

  global.FSApp = {
    S, pages, acts, forms, tools, get, send, auth, downloadText, can, go, draw, refresh, changed, dialog, closeDialog, dlgHead, dlgFoot, confirm, toast,
    mount, giveBack, fillFaces, isPaused, start,
    ui: { esc, cap, words, title, plural, usd, day, clock, ago, ic, btn, seg, hd, ico, row, list, card, col, two, sec, kv, kvh, link, pill, num, bar, empty, fld, face },
  };
})(window);
