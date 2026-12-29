/* FS-Corporation: Money, Settings, the detailed tools, first open and sign-in.
 * Real money and practice money are always shown apart. Keys are never typed or shown here.
 */
(function (global) {
  'use strict';

  const A = global.FSApp; const D = global.FSAppData;
  const { S, pages, acts, forms, tools, get, send, can, go, changed, dialog, closeDialog, dlgHead, dlgFoot, confirm, toast } = A;
  const { esc, words, plural, usd, day, clock, ago, ic, btn, seg, hd, ico, row, list, card, col, two, sec, kv, kvh, link, pill, num, bar, empty, fld } = A.ui;
  const { items, depts, deptName, who, projName, policy, redraw } = D;
  const enc = encodeURIComponent;
  const cents = (v) => Math.round(Number(v) * 100);
  const need = (v, what) => { if (!Number.isFinite(v) || v < 0) throw new Error(what); return v; };

  // ---------------------------------------------------------------- AI names
  const BRAND = { anthropic: 'Claude', openai: 'GPT', gemini: 'Gemini', google: 'Gemini', ollama: 'On this computer', mock: 'Practice AI' };
  const COMPANY = { anthropic: 'Anthropic', openai: 'OpenAI', gemini: 'Google', google: 'Google', openrouter: 'OpenRouter', groq: 'Groq', xai: 'xAI' };
  const local = (p) => /^https?:\/\/(127\.|localhost|\[::1\])/.test((p.body || {}).base_url || '') || ['ollama', 'mock'].includes((p.body || {}).provider);
  const profiles = () => items('profiles', 'profiles');
  function aiParts(p) {
    const b = p.body || {}; const label = String(b.label || '').split(/\s*[,—–]\s*/);
    return { name: label[0] || BRAND[b.provider] || words(p.id), sub: words(label.slice(1).join(', ')) || (local(p) ? 'Costs nothing' : b.model || '') };
  }
  A.aiName = (id) => { const p = profiles().find((x) => x.id === id || (x.body || {}).model === id); return p ? aiParts(p).name : words(id); };
  const company = (id) => COMPANY[String(id || '').toLowerCase()] || words(id);
  const aiIcon = (p) => (local(p) ? 'box' : ((p.body || {}).provider === 'openai' ? 'doc' : 'idea'));
  const works = (p) => p.enabled && (local(p) || p.credential_configured);
  const usage = (id) => items('usage', 'by_profile').find((u) => u.profile_id === id) || {};

  // ---------------------------------------------------------------- Money
  const M3 = (on) => seg([['money', 'This month'], ['money/bills', 'Bills'], ['money/limits', 'Limits'], ['money/investments', 'Investments']], on);
  const last = (iso) => new Date(new Date(iso).getTime() - 864e5); // the end is the first day after the period
  const periodName = (p) => { const a = new Date(p.period_start); const b = last(p.period_end); return (b - a) / 864e5 > 25 && (b - a) / 864e5 < 32 ? new Date(+a + 5 * 864e5).toLocaleDateString('en-US', { month: 'long' }) : `${day(p.period_start)} to ${day(b)}`; };
  pages.money = (main, sub, third) => (sub === 'investments' && global.FSAppInvestments ? global.FSAppInvestments.render(main, third, M3) : sub === 'bills' ? bills() : sub === 'limits' ? limits() : month());
  function month() {
    const m = D.spent(); const f = S.d.finance || {}; const ps = items('periods', 'periods');
    if (S.failed.finance) return hd('Money isn’t available', S.failed.finance.message, M3('money'));
    const used = profiles().map((p) => [p, usage(p.id)]).sort((a, b) => (b[1].cost_cents || 0) - (a[1].cost_cents || 0));
    const head = m.period ? (m.cents == null ? 'This month’s figure isn’t available' : `You’ve spent ${usd(m.cents)} ${m.month ? 'this month' : 'in this budget'}`) : `You’ve spent ${usd(f.billed_cost_cents)} so far`;
    const sub = m.period ? `${m.pct == null ? '' : `That’s ${m.pct}% of your ${usd(m.limit, 1)} limit. `}${m.name} ends ${m.days ? 'in ' + plural(m.days, 'day') : 'today'}.` : 'No monthly limit is set. Set one so spending can’t run away.';
    const open = ps.find((p) => !p.closed);
    return hd(head, sub, M3('money'))
      + two(col(m.cents == null ? '' : m.period ? card(`${bar(m.pct)}<div class="sb gap"><span class="m s">${esc(usd(m.cents))} spent</span><span class="m s">${esc(m.left < 0 ? usd(-m.left) + ' over' : usd(m.left) + ' left')}</span></div>`) : card(btn('Set a monthly limit', { c: 'pri', go: 'money/limits' })),
        sec('Where it went', 'Since the start'), used.length ? list(...used.map(([p, u]) => { const n = aiParts(p); return row(ico(aiIcon(p)), n.name, `${n.sub ? n.sub + '. ' : ''}${u.call_count ? 'Used ' + plural(u.call_count, 'time') : 'Not used yet'}`, num(usd(u.cost_cents || 0))); })) : empty('No AI yet', 'Connect one in Settings.'),
        sec('Months'), ps.length ? list(...ps.map((p) => row(ico(p.closed ? 'check' : 'clock', p.closed ? '' : 'a'), periodName(p), `${p.closed ? 'Closed' : 'Open'}. ${usd(p.limit_cents, 1)} limit`, p.closed ? (open ? '' : btn('Open the next month', { c: 'ok', act: 'nextMonth', arg: p.id, scope: 'company.pause' })) : btn('Close the month', { c: 'ok', act: 'closeMonth', arg: p.id, scope: 'company.pause' }), { c: 'c' }))) : card('<p class="m">No months yet. Setting a limit starts the first one.</p>')),
      col(card(`<h2>Real money</h2>${kv('Spent', usd(f.billed_cost_gross_cents), 'n')}${kv('Credits back', usd(f.billed_adjustment_cents), 'n')}${kv('Earned', usd(f.revenue_cents), 'n')}<div class="kv"><b>So far</b>${num(usd((f.revenue_cents || 0) - (f.billed_cost_cents || 0)))}</div>${f.pricing && f.pricing.model_cents_per_1k_configured === false ? '<p class="m s w">No price is set for AI use, so spending may show as $0. Set it in Settings, System.</p>' : ''}`),
        card(`<h2>Practice money</h2><p class="m s">Pretend credits for planning. Never charged.</p>${kv('Used', usd(((S.d.dash || {}).company || S.d.company || {}).simulated_spend_cents), 'n')}`)));
  }
  acts.closeMonth = (id) => { const p = items('periods', 'periods').find((x) => x.id === id); confirm(`Close ${periodName(p)}?`, 'Its numbers are locked and can’t be changed afterwards.', 'Close the month', async () => { await send('POST', `finance/budget-periods/${enc(id)}/close`, {}); closeDialog(); await changed('Closed.'); }); };
  acts.nextMonth = async (id) => { await send('POST', `finance/budget-periods/${enc(id)}/open-next`, {}); await changed('The next month is open.'); };

  function bills() {
    const all = items('bills', 'provider_invoices'); const live = all.filter((b) => b.status !== 'void'); const off = live.filter((b) => b.unallocated_cents !== 0);
    const st = items('invoices', 'invoices'); const cr = items('adjustments', 'adjustments'); const b0 = off[0];
    const say = (c) => (Math.abs(c) < 100 ? plural(Math.abs(c), 'cent') : usd(Math.abs(c)));
    const today = new Date().toISOString().slice(0, 10);
    return hd(off.length ? (off.length === 1 ? `One bill is ${say(b0.unallocated_cents)} off` : `${off.length} bills don’t match`) : live.length ? 'Every bill matches what we counted' : 'No bills yet',
      b0 ? `${company(b0.provider)}’s bill says ${usd(b0.total_cents)}. We matched ${usd(b0.allocated_cents)}.` : live.length ? 'Nothing to sort out.' : 'Add a bill to check it against what the company used.', M3('money/bills'))
      + two(col(sec('Bills from AI companies'), live.length ? list(...live.map((b) => { const o = b.unallocated_cents !== 0; return row(ico(o ? 'doc' : 'check', o ? 'w' : 'a'), company(b.provider), `Bill ${b.external_id}${o ? '' : '. Matches what we counted'}`, num(usd(b.total_cents)) + (o ? btn('Sort it out', { c: 'ok', act: 'bill', arg: b.id }) : ''), o ? {} : { act: 'bill', arg: b.id }); })) : card('<p class="m">None added.</p>'),
        sec('Your statements'), st.length ? list(...st.map((x) => row(ico('doc'), periodName(x), x.line_count == null ? '' : plural(x.line_count, 'charge'), num(usd(x.total_cents)), { act: 'statement', arg: x.id }))) : card('<p class="m">None made.</p>'),
        sec('Credits and refunds'), cr.length ? list(...cr.map((x) => row(ico('back'), x.reason, `${{ void: 'Cancelled charge', partial_credit: 'Credit', refund: 'Refund' }[x.kind] || words(x.kind)}${x.created_at ? ', ' + day(x.created_at) : ''}`, num(usd(Math.abs(x.amount_cents)))))) : card('<p class="m">None yet.</p>')),
      col(card(`<h2>Add a bill</h2><form data-form="addBill" class="col">${fld('From', 'provider', { opts: [['anthropic', 'Anthropic'], ['openai', 'OpenAI'], ['google', 'Google'], ['other', 'Someone else']] })}<div class="g half">${fld('Amount', 'total', { type: 'number', min: 0, step: '0.01', pre: '$', req: true })}${fld('Date', 'at', { type: 'date', v: today, req: true })}</div>${fld('Bill number', 'number', { req: true })}<p class="err" role="alert"></p>${btn('Add the bill', { c: 'pri wide', submit: true, scope: 'company.pause' })}</form>${btn('Bring in a spreadsheet', { c: 'pl wide', act: 'sheet', scope: 'company.pause' })}`),
        btn('Make a statement', { c: 'wide', i: 'plus', act: 'makeStatement', scope: 'company.pause' }), btn('Record a credit or refund', { c: 'wide', i: 'plus', act: 'credit', scope: 'company.pause' })));
  }
  forms.addBill = async (v, f) => { await send('POST', 'finance/provider-invoices', { provider: v.provider, external_id: v.number.trim(), total_cents: need(cents(v.total), 'Put in an amount.'), issued_at: new Date(v.at + 'T12:00').toISOString() }); f.reset(); f.classList.remove('dirty'); await changed('Bill added.'); };
  acts.bill = async (id) => {
    const b = await get('finance/provider-invoices/' + enc(id)); const costs = items('costs', 'billed_costs');
    const nm = (cid) => { const c = costs.find((x) => x.id === cid); return c ? `${company(c.provider)}, ${day(c.recorded_at) || 'charge'}` : 'A charge'; };
    dialog(`${dlgHead(`${company(b.provider)}, bill ${b.external_id}`, b.unallocated_cents ? `${usd(Math.abs(b.unallocated_cents))} of this bill isn’t matched to anything the company used.` : 'All of it is matched.')}${kv('The bill says', usd(b.total_cents), 'n')}${kv('We matched', usd(b.allocated_cents), 'n')}${(b.allocations || []).map((x) => kv(nm(x.billed_cost_id), usd(x.allocated_cents), 'n')).join('')}${b.unallocated_cents > 0 && b.status !== 'void' && costs.length ? `<form data-form="match"><input type="hidden" name="id" value="${esc(id)}"/>${fld('Match it to a charge', 'cost', { opts: costs.map((c) => [c.id, `${company(c.provider)}, ${usd(c.amount_cents)}${c.recorded_at ? ', ' + day(c.recorded_at) : ''}`]) })}${fld('How much', 'amount', { type: 'number', min: 0, step: '0.01', pre: '$', v: (b.unallocated_cents / 100).toFixed(2), req: true })}${dlgFoot('Match it', { no: 'Close', scope: 'company.pause' })}</form>` : `<div class="fl end">${btn('Close', { act: 'close' })}</div>`}${b.status !== 'void' ? btn('This bill is a mistake', { c: 'pl', act: 'voidBill', arg: id, scope: 'company.pause' }) : ''}`);
  };
  forms.match = async (v) => { await send('POST', `finance/provider-invoices/${enc(v.id)}/allocations`, { billed_cost_id: v.cost, allocated_cents: need(cents(v.amount), 'Put in an amount.') }); closeDialog(); await changed('Matched.'); };
  acts.voidBill = (id) => confirm('Remove this bill?', 'It’s kept in the records as cancelled and no longer counts.', 'Remove it', async () => { await send('POST', `finance/provider-invoices/${enc(id)}/void`, {}); closeDialog(); await changed('Removed.'); }, { danger: true });
  acts.statement = async (id) => { const x = await get('finance/invoices/' + enc(id)); const b = x.body || {}; const l = b.lines || b.line_items || []; dialog(`${dlgHead('Statement for ' + periodName(x))}<div class="scroll">${l.map((y) => kv(`${company(y.provider)}${y.recorded_at ? ', ' + day(y.recorded_at) : ''}`, usd(y.amount_cents), 'n')).join('') || '<p class="m">No charges.</p>'}</div><div class="kv"><b>Total</b>${num(usd(x.total_cents))}</div><div class="fl end">${btn('Close', { act: 'close' })}</div>`); };
  acts.makeStatement = () => { const n = new Date(); const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; dialog(`${dlgHead('Make a statement', 'It lists every real charge between two days.')}<form data-form="makeStatement"><div class="g half">${fld('From', 'a', { type: 'date', v: iso(new Date(n.getFullYear(), n.getMonth(), 1)), req: true })}${fld('To', 'b', { type: 'date', v: iso(n), req: true })}</div>${dlgFoot('Make it')}</form>`); };
  const nextDay = (d) => { const x = new Date(d + 'T00:00'); x.setDate(x.getDate() + 1); return x.toISOString(); };
  forms.makeStatement = async (v) => { await send('POST', 'finance/invoices', { period_start: new Date(v.a + 'T00:00').toISOString(), period_end: nextDay(v.b) }); closeDialog(); await changed('Statement made.'); };
  acts.credit = () => { const c = items('costs', 'billed_costs').filter((x) => x.remaining_creditable_cents > 0); if (!c.length) { toast('There are no charges to credit yet.'); return; } dialog(`${dlgHead('Record a credit or refund')}<form data-form="credit">${fld('Which charge?', 'cost', { opts: c.map((x) => [x.id, `${company(x.provider)}, ${usd(x.amount_cents)}${x.recorded_at ? ', ' + day(x.recorded_at) : ''}`]) })}${fld('What happened?', 'kind', { opts: [['partial_credit', 'Some money back as credit'], ['refund', 'A refund'], ['void', 'The whole charge was cancelled']] })}${fld('How much', 'amount', { type: 'number', min: 0, step: '0.01', pre: '$', help: 'Not needed if the whole charge was cancelled.' })}${fld('Why?', 'reason', { req: true })}${dlgFoot('Record it')}</form>`); };
  forms.credit = async (v) => {
    const p = { kind: v.kind, billed_cost_id: v.cost, reason: v.reason.trim() };
    if (v.kind !== 'void') {
      const n = cents(v.amount); const c = items('costs', 'billed_costs').find((x) => x.id === v.cost);
      if (!(n > 0)) throw new Error('Put in how much came back.');
      if (n > c.remaining_creditable_cents) throw new Error(`That’s more than is left on this charge, ${usd(c.remaining_creditable_cents)}.`);
      p.amount_cents = n;
    }
    await send('POST', 'finance/adjustments', p); closeDialog(); await changed('Recorded.');
  };
  acts.sheet = () => dialog(`${dlgHead('Bring in a spreadsheet', 'Save it as CSV, then choose the file or paste it here.')}<form data-form="sheet"><input type="file" accept=".csv,text/csv" aria-label="Choose a file" data-change="readSheet"/>${fld('What’s in it', 'csv', { lines: 6, req: true, ph: 'provider,external_id,total_cents,issued_at' })}${dlgFoot('Bring it in')}</form>`, { wide: true });
  acts.readSheet = async (_, el) => { const f = el.files[0]; if (f) el.closest('form').querySelector('[name=csv]').value = await f.text(); };
  forms.sheet = async (v) => { const r = await send('POST', 'finance/provider-invoices/import-csv', { csv_text: v.csv }); closeDialog(); await changed(`${plural(r.imported_count || 0, 'bill')} added.`); };

  function limits() {
    const m = D.spent(); const near = profiles().filter((p) => p.spend_limit_cents && (usage(p.id).cost_cents || 0) >= p.spend_limit_cents * 0.9); const n = new Date();
    const line = (p) => { const u = usage(p.id); const a = aiParts(p); const c = u.cost_cents || 0; return `<div class="row lim">${ico(aiIcon(p))}<div class="t"><b>${esc(a.name)}</b><div class="m s">${esc(a.sub)}</div>${p.spend_limit_cents ? bar(c / p.spend_limit_cents * 100) : ''}</div><div class="amt">${num(usd(c))}<div class="m s">spent</div></div><label class="fld"><span class="pre">$</span><input name="${esc(p.id)}" type="number" min="0" step="0.01" placeholder="No limit" aria-label="Limit for ${esc(a.name)}" value="${p.spend_limit_cents ? (p.spend_limit_cents / 100).toFixed(2) : ''}"/></label></div>`; };
    return hd(near.length ? `${aiParts(near[0]).name} is ${(usage(near[0].id).cost_cents || 0) >= near[0].spend_limit_cents ? 'at' : 'near'} its limit` : 'Nothing is near its limit', 'When a limit is reached, that AI stops until you raise it.', M3('money/limits'))
      + two(profiles().length ? `<form data-form="limits" class="col">${list(...profiles().map(line))}<p class="err" role="alert"></p><div>${btn('Save the limits', { c: 'pri', submit: true, scope: 'model.assign' })}</div></form>` : empty('No AI yet', 'Connect one first, then set its limit.', btn('Connect an AI', { c: 'pri', go: 'settings' })),
        m.period ? card(`<h2>The whole month</h2>${kv('Company limit', usd(m.limit), 'n')}${kv('Spent', usd(m.cents), 'n')}<p class="m s">${esc(day(m.period.period_start))} to ${esc(day(last(m.period.period_end)))}. A month’s limit is fixed once it’s open. When you close the month, you can open the next with the same limit.</p>`)
          : card(`<h2>The whole month</h2><form data-form="monthLimit" class="col">${fld('Company limit', 'limit', { type: 'number', min: 0, step: '0.01', pre: '$', req: true })}<p class="m s">For ${esc(n.toLocaleDateString('en-US', { month: 'long' }))}. It can’t be changed once the month is open.</p><p class="err" role="alert"></p>${btn('Set the limit', { c: 'pri wide', submit: true, scope: 'company.pause' })}</form>`));
  }
  forms.limits = async (v, f) => {
    let n = 0;
    for (const p of profiles()) {
      const c = v[p.id] ? need(cents(v[p.id]), 'A limit can’t be less than zero.') : 0;
      if (c !== (p.spend_limit_cents || 0)) { await send('POST', `model-profiles/${enc(p.id)}/spend-limit`, { spend_limit_usd: c / 100 }); n += 1; } // eslint-disable-line no-await-in-loop
    }
    f.classList.remove('dirty'); await changed(n ? 'Limits saved.' : 'Nothing changed.');
  };
  forms.monthLimit = async (v, f) => { const n = new Date(); await send('POST', 'finance/budget-periods', { scope: 'company', period_start: new Date(n.getFullYear(), n.getMonth(), 1).toISOString(), period_end: new Date(n.getFullYear(), n.getMonth() + 1, 1).toISOString(), limit_cents: need(cents(v.limit), 'Put in a limit.') }); f.classList.remove('dirty'); await changed('The limit is set.'); };

  // ---------------------------------------------------------------- Settings
  const S5 = (on) => seg([['settings', 'AI'], ['settings/rules', 'Rules'], ['settings/phones', 'Phones'], ['settings/connections', 'Connections'], ['settings/system', 'System']], on);
  pages.settings = function settings(main, sub, id) {
    if (sub === 'rules') return rules();
    if (sub === 'phones') return phones();
    if (sub === 'connections') return connections();
    if (sub === 'system') return system();
    if (sub === 'advanced') return id && tools[id] ? toolPage(main, id) : advanced();
    return ai();
  };
  let allRoles = false;
  const roleName = (r) => (r.scope_kind === 'department' ? deptName(r.scope_id) : r.scope_kind === 'employee' ? who(r.scope_id) : String(r.label || '').replace(/ \(.*\)$/, '') || words(r.scope_id));
  function ai() {
    const ps = profiles(); const ready = ps.filter(works); const paid = new Set(ready.filter((p) => !local(p)).map((p) => (p.body || {}).provider)).size; const loc = ready.some(local);
    const rs = items('roles', 'roles'); const co = rs.find((r) => r.scope_kind === 'company'); const ds = rs.filter((r) => r.scope_kind === 'department'); const rest = rs.filter((r) => !['company', 'department'].includes(r.scope_kind));
    const picks = ds.slice().sort((a, b) => !!b.direct_profile_id - !!a.direct_profile_id); const shown = allRoles ? picks.concat(rest) : picks.slice(0, 4); const more = picks.length + rest.length - shown.length;
    const pick = (r, first) => `<select data-change="role" data-arg="${esc(r.scope_kind)}|${esc(r.scope_id)}" aria-label="AI for ${esc(first ? 'the whole company' : roleName(r))}" ${can('model.assign') ? '' : 'disabled'}><option value="">${first ? 'None' : r.scope_kind === 'department' ? 'Same as company' : 'Same as department'}</option>${ps.map((p) => `<option value="${esc(p.id)}" ${r.direct_profile_id === p.id ? 'selected' : ''}>${esc(aiParts(p).name)}</option>`).join('')}</select>`;
    return hd(ready.length ? `${plural(ready.length, 'AI')} ${ready.length === 1 ? 'is' : 'are'} ready` : 'No AI is ready yet', ready.length ? `${paid ? plural(paid, 'AI company is', 'AI companies are') + ' connected' : 'No AI company is connected'}${loc ? (paid ? ', and one runs on this computer' : '. One runs on this computer') : ''}.` : 'Your people need one to think with.', S5('settings'))
      + two(col(sec('Who uses which'), rs.length ? list(co ? row(ico('office', 'a'), 'Whole company', 'Used unless you pick another below', pick(co, true)) : '', ...shown.map((r) => row(ico('people'), roleName(r), [r.scope_kind === 'position' ? r.department_name : r.scope_kind === 'employee' ? 'One person' : '', r.direct_profile_id ? 'Your pick' : ''].filter(Boolean).join('. '), pick(r), { c: 'c' })), more > 0 || allRoles ? `<div class="kv">${link(allRoles ? 'Show fewer' : `Show ${more} more, or pick for one person`, { act: 'roles' })}</div>` : '') : empty('Nothing to choose yet', 'Connect an AI first.'),
        `<div class="fl">${btn('Pick the best for everyone', { c: 'ok', act: 'best', scope: 'model.assign' })}<span class="m s">Keeps the ones you picked yourself.</span></div>`),
      col(card(`<h2>Your AIs</h2>${ps.map((p) => { const a = aiParts(p); return row(ico(aiIcon(p)), a.name, local(p) ? 'No key needed' : p.credential_configured ? 'Connected' : 'Needs a key', `<button type="button" role="switch" aria-checked="${p.enabled}" aria-label="${esc(a.name)}" class="sw ${p.enabled ? 'on' : ''}" data-act="ai" data-arg="${esc(p.id)}" ${can('model.assign') ? '' : 'disabled'}></button>`, { c: 'c' }); }).join('') || '<p class="m s">None yet.</p>'}${btn('Add another', { c: 'wide', i: 'plus', act: 'addAi' })}`),
        card(`<h2>Try it</h2><p class="m s">See which AI a person would use for a job.</p>${btn('Check a person', { c: 'wide', act: 'tryAi' })}`)));
  }
  acts.roles = () => { allRoles = !allRoles; redraw(); };
  acts.role = async (arg, el) => { const [k, id] = arg.split('|'); if (el.value) await send('POST', 'model-assignments', { scope_kind: k, scope_id: id, profile_id: el.value }); else await send('DELETE', `model-assignments/${enc(k)}/${enc(id)}`); el.blur(); await changed('Saved.'); };
  acts.best = async () => { const r = await send('POST', 'model-routing/auto-assign', { overwrite_existing: false }); await changed(r.ok === false ? 'No connected AI to pick from yet.' : 'Everyone has an AI.'); };
  acts.ai = async (id) => { const p = profiles().find((x) => x.id === id); await send('POST', `model-profiles/${enc(id)}/toggle`, { enabled: !p.enabled }); await changed(`${aiParts(p).name} is ${p.enabled ? 'off' : 'on'}.`); };
  acts.addAi = () => dialog(`${dlgHead('Connect an AI', 'Keys stay on this computer. You never type one into this page.')}${kv('1', 'Open “FS-Corporation API Manager” on this computer')}${kv('2', 'Paste the key from the AI company there and save')}${kv('3', 'Come back and press the button below')}<p class="err" role="alert"></p><div class="fl end wrap">${btn('Set one up by hand', { c: 'pl', go: 'settings/advanced/ai' })}${btn('Add the usual ones', { act: 'usual', scope: 'model.assign' })}${btn('I’ve added my key', { c: 'pri', act: 'keyDone' })}</div>`);
  acts.usual = async () => { const r = await send('POST', 'model-profiles/seed-defaults', {}); closeDialog(); await changed(r.created ? `${plural(r.created, 'AI')} added to the list.` : 'You already have the usual ones.'); };
  acts.keyDone = async () => { const c = await get('company/api-connection'); if (!c.connected) throw new Error('No key found yet. Check it’s saved in the API Manager, then try again.'); closeDialog(); await changed('Connected.'); };
  acts.tryAi = () => dialog(`${dlgHead('Which AI would they use?')}<form data-form="tryAi">${fld('Person', 'who', { opts: D.peopleOpts() })}${fld('Kind of job', 'cap', { opts: [['text', 'Writing'], ['reasoning', 'Hard thinking'], ['code_generation', 'Writing code'], ['code_review', 'Checking code'], ['vision', 'Looking at pictures']] })}${fld('Who may see the work', 'cls', { opts: [['public', 'Anyone'], ['internal', 'Company only'], ['restricted', 'Only who you name']] })}<p class="ans"></p>${dlgFoot('Check', { no: 'Close' })}</form>`);
  forms.tryAi = async (v, f) => {
    const p = D.person(v.who); const q = new URLSearchParams({ capability: v.cap, classification: v.cls }); if (p) { q.set('employee_id', p.id); q.set('position_id', p.position_id); q.set('department_id', p.position_id.split(':')[0]); }
    const r = await get('model-routing/resolve?' + q); const id = r.profile_id || r.effective_profile_id || (r.profile || {}).id;
    f.querySelector('.ans').innerHTML = id ? `They’d use <b class="a">${esc(A.aiName(id))}</b>.` : 'Nothing is set up for that.';
  };

  // rules
  const verbs = { draft: 'write', review: 'check work', prepare_pr: 'prepare code' };
  const canDo = (g) => { const l = (g.actions || []).filter((a) => !(g.requires_approval || []).includes(a)).map((a) => verbs[a] || words(a).toLowerCase()); return l.length ? 'Can ' + (l.length > 1 ? l.slice(0, -1).join(', ') + ' and ' + l[l.length - 1] : l[0]) : 'Asks about everything'; };
  function rules() {
    const gov = S.d.gov || {}; const g = policy().grants || {}; const wait = (gov.proposals || []).filter((p) => p.status === 'pending'); const dl = (gov.delegations || []).filter((d) => d.status === 'active' && (!d.expires_at || new Date(d.expires_at) > new Date())); const vs = gov.versions || []; const now = policy().version;
    return hd('You have the last word', Object.keys(g).length ? 'Departments can do these things without asking. Everything else comes to you.' : 'Nobody may do anything without asking you.', S5('settings/rules'))
      + two(col(...wait.map((p) => card(`<div class="fl">${ico('doc', 'w')}<div class="t"><h2>${esc(who(p.author))} wants a rule changed</h2><p class="m s">${esc(D.ruleLine(p))}</p></div>${btn('Review', { c: 'ok', go: 'today/rule/' + enc(p.id) })}</div>`)),
        sec('Without asking you'), Object.keys(g).length ? list(...Object.keys(g).map((k) => row(ico('people'), who(k), `${canDo(g[k])}. ${g[k].per_action_cents ? `Up to ${usd(g[k].per_action_cents, 1)} a task` : 'Spends nothing'}`, btn('Change', { act: 'rule', arg: k, scope: 'policy.propose' })))) : card('<p class="m">Nobody.</p>'),
        sec('For a while'), dl.length ? list(...dl.map((d) => row(ico('clock'), `${who(d.grantee)}${(d.projects || []).length ? ', on ' + d.projects.map(projName).join(' and ') : ''}`, `Up to ${usd(d.budget_cents, 1)} in all${d.expires_at ? ', until ' + day(d.expires_at) : ''}`, btn('Take it back', { c: 'stop', act: 'takeBack', arg: d.id, scope: 'delegation.revoke' })))) : card('<p class="m">Nobody has extra room right now.</p>')),
      col(card(`<h2>Earlier rules</h2>${vs.slice(0, 6).map((v) => kvh('Version ' + v.version, v.version === now ? pill('Now', 'a') : link('Go back to this', { act: 'backTo', arg: v.version, scope: 'policy.approve' }))).join('') || '<p class="m s">None.</p>'}`), btn('Give someone more room', { c: 'wide', i: 'plus', act: 'room', scope: 'delegation.propose' }),
        card('<h2>Always yours</h2><p class="m s">Changing rules, promotions, opening departments and new rooms always wait for you.</p>')));
  }
  acts.rule = (k) => { const g = policy().grants[k]; dialog(`${dlgHead('Change the rule for ' + who(k), 'You’ll see exactly what changes before it takes effect.')}<form data-form="rule"><input type="hidden" name="k" value="${esc(k)}"/><div class="g half">${fld('A task, without asking', 'per', { type: 'number', min: 0, step: '0.01', pre: '$', v: (g.per_action_cents / 100).toFixed(2), req: true })}${fld('In all', 'all', { type: 'number', min: 0, step: '0.01', pre: '$', v: (g.budget_cents / 100).toFixed(2), req: true })}</div>${fld('Why?', 'reason', { req: true })}${dlgFoot('See what changes')}</form>`); };
  forms.rule = async (v) => {
    const next = JSON.parse(JSON.stringify(policy())); next.version += 1;
    Object.assign(next.grants[v.k], { per_action_cents: need(cents(v.per), 'Put in an amount.'), budget_cents: need(cents(v.all), 'Put in an amount.') });
    if (next.grants[v.k].per_action_cents > next.grants[v.k].budget_cents) throw new Error('One task can’t be more than the whole amount.');
    const r = await send('POST', 'policy-proposals', { policy: next, reason: v.reason.trim() }); closeDialog(); await changed(); go('today/rule/' + enc(r.id));
  };
  acts.backTo = (v) => confirm(`Go back to version ${v}?`, 'Everyone’s rules go back to how they were then, right away.', 'Go back', async (x) => { await send('POST', 'policy/rollback', { target_version: Number(v), reason: x.reason.trim() }); closeDialog(); await changed('The earlier rules are back.'); }, { reason: 'Why?' });
  acts.takeBack = (id) => confirm('Take it back?', 'They go back to the usual rules, and work waiting under it stops.', 'Take it back', async () => { await send('POST', `delegations/${enc(id)}/revoke`, {}); closeDialog(); await changed('Taken back.'); }, { danger: true });
  acts.room = () => dialog(`${dlgHead('Give someone more room', 'For one project, for a while.')}<form data-form="room2">${fld('Who', 'grantee', { opts: D.peopleOpts().concat(depts().filter((d) => d.seat && d.seat.principal_id && !D.person(d.seat.principal_id)).map((d) => [d.seat.principal_id, `Head of ${d.name}`])) })}${fld('Project', 'project', { opts: D.projOpts() })}<fieldset><legend class="lb">What may they do?</legend>${Object.keys(verbs).map((k) => `<label class="fl"><input type="checkbox" name="a:${k}" ${k === 'prepare_pr' ? '' : 'checked'}/>${esc(words(verbs[k]))}</label>`).join('')}</fieldset><div class="g half">${fld('A task', 'per', { type: 'number', min: 0, step: '0.01', pre: '$', v: '10.00', req: true })}${fld('In all', 'all', { type: 'number', min: 0, step: '0.01', pre: '$', v: '50.00', req: true })}</div>${fld('Until', 'until', { type: 'date', v: new Date(Date.now() + 30 * 864e5).toISOString().slice(0, 10), req: true })}${dlgFoot('Give it')}</form>`);
  forms.room2 = async (v) => { const a = Object.keys(v).filter((k) => k.startsWith('a:')).map((k) => k.slice(2)); if (!a.length) throw new Error('Pick at least one thing they may do.'); if (!v.project) throw new Error('Pick a project.'); await send('POST', 'delegations', { grantee: v.grantee, actions: a, projects: [v.project], budget_cents: need(cents(v.all), 'Put in an amount.'), per_action_cents: need(cents(v.per), 'Put in an amount.'), expires_at: new Date(v.until + 'T23:59').toISOString() }); closeDialog(); await changed('Done.'); };

  // phones
  let level = null; let square = null;
  const LV = { admin: ['Everything', 'Approve, answer, pause the company'], user: ['Look and ask', 'See it all, send you questions'], read_only: ['Look only', 'See it all, change nothing'] };
  function phones() {
    const r = S.d.remote; if (!r) return hd('Phones aren’t available', (S.failed.remote || {}).message || '', S5('settings/phones'));
    const lv = (r.pairing_levels || []).slice().reverse(); if (!level && lv[0]) level = lv[0].id; const ds = r.paired_devices || [];
    const live = square && new Date(square.expires_at || Date.now() + 1) > new Date();
    return hd('Run the company from your phone', live ? 'Point your phone’s camera at the square. It works once.' : 'Pick what the phone can do, then make a square to scan.', S5('settings/phones'))
      + two(col(card(`<div class="fl pair"><div class="qr" id="fs-qr">${live ? '' : `<span class="m">${ic('phone', 56)}</span>`}</div><div class="col t"><span class="lb">What this phone can do</span>${lv.map((l) => { const t = LV[l.id] || [l.label, l.summary]; return `<button type="button" role="radio" aria-checked="${l.id === level}" class="pick ${l.id === level ? 'on' : ''}" data-act="level" data-arg="${esc(l.id)}"><span class="rd"></span><span><b>${esc(t[0])}</b><span class="m s">${esc(t[1])}</span></span></button>`; }).join('')}<p class="err" role="alert"></p>${btn(live ? 'Make a new square' : 'Make the square', { c: live ? 'wide' : 'pri wide', act: 'square', scope: 'company.pause' })}${live && square.expires_at ? `<span class="m s">Works until ${esc(clock(square.expires_at))}.</span>` : ''}</div></div>`),
        r.recommended_url || r.tailnet_ipv4 ? '' : card('<p class="m s">Your phone needs to reach this computer. Use the same Wi-Fi, or set up Tailscale to use it from anywhere.</p>')),
      card(`<h2>Your phones</h2>${ds.length ? ds.map((d) => row(ico('phone', 'a'), d.label || 'Phone', `${d.access_level && LV[d.access_level] ? LV[d.access_level][0] + '. ' : ''}${d.redeemed_at ? 'Since ' + day(d.redeemed_at) : ''}`, '', { c: 'c' }) + btn('Disconnect', { c: 'stop wide', act: 'unpair', arg: d.principal_id, scope: 'company.pause' })).join('') : '<p class="m s">None connected.</p>'}`));
  }
  pages.settings.after = (main) => {
    const q = main.querySelector('#fs-qr');
    // The square is an SVG made by this server. An <img> shows it without letting it run anything.
    if (q && square && square.qr_svg && !q.firstElementChild) { const i = new Image(); i.alt = 'Square to scan with your phone'; i.src = 'data:image/svg+xml;utf8,' + encodeURIComponent(square.qr_svg); q.appendChild(i); }
  };
  acts.level = (id) => { level = id; square = null; redraw(); };
  acts.square = async () => { square = await send('POST', 'remote-access/pairing', { access_level: level }); redraw(); };
  acts.unpair = (id) => confirm('Disconnect this phone?', 'It can’t see or change anything until you connect it again.', 'Disconnect', async () => { await send('POST', `remote-access/revoke/${enc(id)}`, {}); closeDialog(); await changed('Disconnected.'); }, { danger: true });

  // connections
  function connections() {
    const gh = S.d.github || {}; const push = S.d.push || {}; const fs = items('feeds', 'feeds'); const sc = items('secrets', 'secrets'); const n = sc.filter((s) => s.configured).length;
    return hd(gh.configured ? 'GitHub is connected' : 'GitHub isn’t connected', gh.configured ? 'Finished code can go there once you accept it.' : 'Finished code stays on this computer.', S5('settings/connections'))
      + two(col(list(row(ico('box', gh.configured ? 'a' : ''), 'GitHub', gh.configured ? 'Connected' : 'Not set up', btn(gh.configured ? 'See details' : 'How to set it up', { act: 'how', arg: 'github' })), row(ico('phone', push.configured ? 'a' : ''), 'Phone alerts', push.configured ? 'Your phone buzzes when something needs you' : 'Not set up', btn(push.configured ? 'See details' : 'How to set it up', { act: 'how', arg: 'push' }))),
        sec('News sources'), fs.length ? list(...fs.map((f) => row(ico('news', f.status === 'approved' ? 'a' : ''), words(f.id), f.url, f.status === 'approved' ? btn('Check now', { act: 'feed', arg: f.id + '|poll', scope: 'company.pause' }) + btn('Pause', { act: 'feed', arg: f.id + '|pause', scope: 'company.pause' }) + btn('Remove', { c: 'pl', act: 'feedGone', arg: f.id, scope: 'company.pause' }) : pill(f.status === 'paused' ? 'Paused' : 'Removed') + btn('Turn on', { c: 'ok', act: 'feedOn', arg: f.id, scope: 'project.enroll' })))) : card('<p class="m">None yet.</p>'), `<div>${btn('Add a source', { i: 'plus', act: 'source', scope: 'project.enroll' })}</div>`),
      card(`<h2>Keys on this computer</h2><p class="m s">${n} of ${sc.length} are set. Only whether a key is set is ever shown.</p>${sc.map((s) => kvh(keyName(s.name), s.configured ? '<span class="a">Set</span>' : '<span class="m">Not set</span>')).join('')}`));
  }
  const keyName = (k) => words(String(k).toLowerCase()).replace(/\bapi\b/gi, 'API').replace(/openai/i, 'OpenAI').replace(/github/i, 'GitHub').replace(/vapid/i, 'Phone alerts');
  const HOW = { github: ['Connect GitHub', 'This is set up on the computer that runs the company, not on this page, so keys stay safe there.', ['Create a GitHub App for your account', 'Add its details to the company’s settings file', 'Start the company again'], 'docs/github'], push: ['Turn on phone alerts', 'This is set up on the computer that runs the company.', ['Run scripts/generate_vapid_keys.py', 'Add the keys it makes to the company’s settings file', 'Start the company again, then allow alerts on your phone'], ''] };
  acts.how = (k) => { const h = HOW[k]; const s = S.d[k] || {}; dialog(`${dlgHead(h[0], h[1])}${h[2].map((x, i) => kv(String(i + 1), x)).join('')}${s.detail ? `<p class="m s">${esc(s.detail)}</p>` : ''}<div class="fl end">${btn('Close', { act: 'close' })}</div>`); };
  acts.feed = async (arg) => { const [id, w] = arg.split('|'); await send('POST', `feeds/${enc(id)}/${w}`, {}); await changed(w === 'poll' ? 'Checked for news.' : 'Paused.'); };
  acts.feedOn = async (id) => { const f = items('feeds', 'feeds').find((x) => x.id === id); await send('POST', 'feeds', { id, url: f.url }); await changed('It’s on.'); };
  acts.feedGone = (id) => confirm('Stop reading from this source?', 'Stories you already have stay.', 'Remove it', async () => { await send('POST', `feeds/${enc(id)}/revoke`, {}); closeDialog(); await changed('Removed.'); }, { danger: true });

  // system
  function system() {
    const w = S.d.workers || {}; const hs = items('hosts', 'hosts'); const okW = !!(w.ready || w.container_dispatch_ready); const gh = (S.d.github || {}).configured; const pu = (S.d.push || {}).configured; const audit = (S.d.company || {}).audit_valid; const ota = S.d.ota || {};
    const st = (ok) => (ok ? pill('Working', 'a') : ''); const bad = [audit === false, hs.some((h) => h.enabled && h.state && !['online', 'ready', 'healthy'].includes(h.state))].filter(Boolean).length; const extra = [okW, gh, pu].filter((x) => !x).length;
    const isDesktopLocal = !!(S.d.authMode && (S.d.authMode.desktop_mode || S.d.authMode.auth_provider === 'local-desktop'));
    return hd(bad ? 'Something needs a look' : 'Everything important is working', extra ? `${extra === 1 ? 'One extra isn’t' : ['', '', 'Two', 'Three'][extra] + ' extras aren’t'} set up. You can run without ${extra === 1 ? 'it' : 'them'}.` : 'Everything is set up.', S5('settings/system'))
      + two(col(list(row(ico(audit === false ? 'x' : 'check', audit === false ? 'w' : 'a'), 'The company', `Running, version ${(S.d.health || {}).version || 'not known'}${audit === false ? '. The history doesn’t add up' : ''}`, audit === false ? pill('Look into it', 'w') : st(true)),
        row(ico(ota.update_available ? 'up' : 'check', ota.update_available ? 'w' : 'a'), 'Software updates', ota.update_available && ota.latest_version ? `Version ${ota.latest_version} is available` : `Up to date (${ota.current_version || (S.d.health || {}).version || 'current'})`, btn(ota.update_available ? 'Review update' : 'Check updates', { c: ota.update_available ? 'ok' : '', go: 'settings/advanced/updates' })),
        row(ico(okW ? 'check' : 'minus', okW ? 'a' : ''), 'Workers', okW ? 'Kept apart from your files' : 'Not kept apart from your files yet', okW ? st(true) : btn('Set up', { c: 'ok', go: 'settings/advanced/system' })),
        ...hs.map((h) => { const good = h.enabled && ['online', 'ready', 'healthy', undefined].includes(h.state); return row(ico(good ? 'check' : 'minus', good ? 'a' : ''), h.label, `A second computer. ${h.last_heartbeat_at ? 'Heard from it ' + ago(h.last_heartbeat_at) : 'Not heard from yet'}`, (good ? st(true) : pill(h.enabled ? 'Not answering' : 'Off', h.enabled ? 'w' : '')) + btn('Change', { act: 'host', arg: h.id, scope: 'company.pause' })); }),
        row(ico(gh ? 'check' : 'minus', gh ? 'a' : ''), 'GitHub', gh ? 'Connected' : 'Not connected, so finished code stays here', gh ? st(true) : btn('Set up', { c: 'ok', act: 'how', arg: 'github' })), row(ico(pu ? 'check' : 'minus', pu ? 'a' : ''), 'Phone alerts', pu ? 'Your phone buzzes when something needs you' : 'Your phone won’t buzz when something needs you', pu ? st(true) : btn('Set up', { c: 'ok', act: 'how', arg: 'push' }))),
        `<div class="fl">${btn('Check again', { act: 'reload' })}${btn('Add a computer', { i: 'plus', act: 'addHost', scope: 'company.pause' })}</div>`),
      col(card(`<h2>Right now</h2>${D.sessions().slice(0, 4).map((a) => row('', `${(a.participants || []).map(who).slice(0, 2).join(' and ') || deptName(a.department_id)}: ${D.doing(a).toLowerCase()}`, 'Since ' + clock(a.started_at), '', { c: 'c' })).join('') || '<p class="m s">Nothing is happening.</p>'}<div class="kv">${link('See the full history', { go: 'settings/advanced/history' })}</div>`),
        `<button type="button" class="card sb" data-go="settings/advanced"><span><h2>Advanced</h2><span class="m s">Time limits, clean-up and technical details</span></span>${ic('chev', 20)}</button>`, `<div class="fl sb"><span class="m s">${esc(signedIn())}</span>${isDesktopLocal ? '' : btn('Sign out', { c: 'pl', act: 'signOut' })}</div>`));
  }
  /** Who this browser is signed in as, and how much it may do. */
  function signedIn() {
    const am = S.d.authMode || {};
    if (am.desktop_mode || am.auth_provider === 'local-desktop') return 'Local desktop app. Automatic owner access.';
    const s = S.d.session || {}; const u = s.fstech_user && s.fstech_user.username;
    const may = s.access_level === 'read_only' || !(can('company.pause') || can('project.enroll') || can('organization.write')) ? 'Can look, not change' : s.access_level && s.access_level !== 'admin' ? 'Can do some things' : 'Can do everything';
    return (u ? `Signed in as ${u}. ` : 'Signed in with a key. ') + may;
  }
  acts.signOut = () => confirm('Sign out on this computer?', 'The company keeps running.', 'Sign out', async () => { document.getElementById('ceo-signout-btn').click(); closeDialog(); S.loaded = false; setTimeout(() => A.refresh(), 400); });
  acts.addHost = () => dialog(`${dlgHead('Add a computer', 'Work can run there too.')}<form data-form="addHost">${fld('Name', 'label', { req: true, ph: 'Workshop PC' })}${fld('Its secure address', 'url', { type: 'url', ph: 'https://', req: true })}${dlgFoot('Add it')}</form>`);
  forms.addHost = async (v) => { const r = await send('POST', 'worker-hosts', { label: v.label.trim(), base_url: v.url.trim() }); await changed(); dialog(`${dlgHead(r.label + ' is added', 'Put this code on that computer. It’s shown only once.')}<pre class="raw">${esc(r.token)}</pre><div class="fl end">${btn('I’ve saved it', { c: 'pri', act: 'close' })}</div>`); };
  acts.host = (id) => { const h = items('hosts', 'hosts').find((x) => x.id === id); dialog(`${dlgHead(h.label, h.base_url)}<p class="err" role="alert"></p><div class="fl end wrap">${btn('Close', { act: 'close' })}${btn('Remove it', { c: 'stop', act: 'hostGone', arg: id })}${btn(h.enabled ? 'Stop using it' : 'Use it again', { c: 'pri', act: 'hostUse', arg: id })}</div>`); };
  acts.hostUse = async (id) => { const h = items('hosts', 'hosts').find((x) => x.id === id); await send('POST', `worker-hosts/${enc(id)}/${h.enabled ? 'disable' : 'enable'}`, {}); closeDialog(); await changed('Saved.'); };
  acts.hostGone = (id) => confirm('Remove this computer?', 'It can’t do any more work for the company.', 'Remove it', async () => { await send('DELETE', `worker-hosts/${enc(id)}`); closeDialog(); await changed('Removed.'); }, { danger: true });

  // ---------------------------------------------------------------- Advanced: every detailed panel, unchanged underneath
  const T = (t, s, ids) => ({ t, s, ids });
  Object.assign(tools, {
    decisions: T('Decisions', 'Every decision and note, with its details', ['decisions']), consultant: T('Consultant', 'Ideas, approvals and what they changed', ['consultant']),
    generate: T('Fill the company in one go', 'Hire for every department and plan a project', ['auto-launch-studio']), office: T('Office, detailed', 'Every view, tool and room record', ['hq-grid-wrap']),
    projects: T('Projects, detailed', 'Tasks, hand-outs, GitHub and skills', ['projects']), helping: T('Between departments', 'Requests, with every field', ['cross-department']),
    repos: T('Repositories', 'Department repos, local folders and GitHub PAT browser', ['repository-work']),
    metrics: T('Office metrics', 'Event-backed harmony, efficiency, quality and health', ['office-metrics']),
    scorecard: T('Scorecard and goals', 'Numbers for any dates', ['scorecard']), upgrades: T('Company upgrades', 'New rooms and what they need', ['corporate-upgrades']),
    hiring: T('Hiring, detailed', 'Every candidate, and changes before you hire', ['recruiting-office']), staff: T('Staff records', 'Levels, training and staffing', ['people']),
    departments: T('Departments, detailed', 'Seats, order, groups of departments', ['departments']), inbox: T('Work for department heads', 'What’s waiting to be given out', ['head-inbox']),
    money: T('Money, detailed', 'Every charge, statement and month', ['budget']), news: T('News, detailed', 'Stories and what they affect', ['intelligence']),
    ai: T('AI, detailed', 'Models, prices, tests and exact picks', ['agent-routing']), rules: T('Rules, detailed', 'The full rule text', ['governance']),
    updates: T('Software updates', 'Check, verify SHA-256 and install updates', ['ota-updates-panel']),
    system: T('Technical settings', 'Time limits, prices, computers and clean-up', ['settings']), status: T('Company record', 'Totals and checks', ['status']),
    history: T('History', 'Everything that happened, newest details included', ['activity', 'diagnostics']), phones: T('Phones, detailed', 'Addresses and permissions', ['pairing']),
  });
  function advanced() {
    return hd('Advanced', 'Every control the company has, with all the details. You rarely need these.', '', ['settings/system', 'Settings'])
      + list(...Object.keys(tools).map((k) => row('', tools[k].t, tools[k].s, '', { go: 'settings/advanced/' + k, c: 'c' })));
  }
  function toolPage(main, id) {
    main.innerHTML = hd(tools[id].t, tools[id].s, '', ['settings/advanced', 'Advanced']) + '<div class="old"></div>';
    A.mount(main.querySelector('.old'), tools[id].ids);
    if (id === 'office') { try { worldEngine.setMode('3d'); worldEngine.resize3D(); } catch (_) { /* no floor yet */ } } // eslint-disable-line no-undef
    return undefined;
  }
  // A detailed panel refreshes itself; redrawing the page around it would lose what is typed.
  const livePage = (main) => { if (S.route[1] === 'advanced' && S.route[2]) return; delete main.dataset.at; A.draw(true); };
  pages.settings.live = livePage;

  // ---------------------------------------------------------------- first open and sign-in
  pages.first = () => {
    const on = !!(S.d.conn || {}).connected; const hired = D.staff().length;
    return `<div class="first"><h1 tabindex="-1">Let’s open your company</h1><p class="m">Three steps. Then you give it something to do.</p>${list(row(ico(on ? 'check' : 'idea', 'a'), '1. Connect an AI', on ? 'Connected' : 'Your people think with it. You’ll need a key from Claude or GPT', on ? '' : btn('Connect', { c: 'pri', act: 'addAi' })), row(ico(hired ? 'check' : 'people'), '2. Hire your people', 'We can fill every department for you', on ? btn('Hire them', { c: 'pri', act: 'everyone', scope: 'organization.write' }) : '<span class="m s">After step 1</span>'), row(ico('office'), '3. Open the office', 'A ready-made floor with a room for each department', hired ? btn('Open it', { c: 'pri', act: 'floor', scope: 'organization.write' }) : '<span class="m s">After step 2</span>'))}${card(`<div class="fl">${ico('money')}<div><h2>You won’t be charged by surprise</h2><p class="m s">Set a dollar limit for each AI. It stops when it gets there.</p></div></div>`)}</div>`;
  };
  acts.everyone = () => confirm('Hire someone for every department?', 'Your AI writes each person. This uses real AI money, within your limits.', 'Hire them', async () => { await send('POST', 'company/auto-generate-workforce', { include_dormant: true }); closeDialog(); await changed('Your people are here.'); });
  pages.signin = (main) => { main.innerHTML = `<div class="first"><h1 tabindex="-1">Sign in to your company</h1><p class="m">Paste the owner key you were given when it was set up. It stays in this browser.</p><div class="card old"></div></div>`; A.mount(main.querySelector('.old'), ['owner-token-row', 'owner-token-status']); };

  A.start();
})(window);
