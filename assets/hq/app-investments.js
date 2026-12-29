/* FS-Corporation: Investment Departments, Paper-Trading ("Pretend Money") Portfolios,
 * Pure-SVG Real-Time Value Trend Graphs & Allocation Charts, Market Learning Loop,
 * and Proof-of-Concept-Gated Live Broker / Crypto Wallet Connectors (E*TRADE, Alpaca,
 * Schwab, Coinbase, Kraken, EVM & Solana wallets).
 * Every figure comes strictly from persisted API data; zero fabricated live quotes.
 */
(function (global) {
  'use strict';

  const A = global.FSApp;
  const { S, acts, forms, send, go, changed, dialog, closeDialog, dlgHead, dlgFoot, toast } = A;
  const { esc, cap, words, plural, usd, day, clock, ic, btn, seg, hd, ico, row, list, card, col, two, sec, kv, kvh, pill, num, bar, empty, fld } = A.ui;
  const enc = encodeURIComponent;

  const PALETTE = ['#5b9bff', '#34d399', '#a78bfa', '#fbbf24', '#38bdf8', '#f472b6', '#fb7185', '#94a3b8'];
  let autoPollTimer = null;
  let autoPollId = null;

  const bpsPct = (bps) => {
    const n = Number(bps || 0) / 100;
    return `${n >= 0 ? '+' : ''}${n.toFixed(2)}%`;
  };
  const wtPct = (bps) => `${(Number(bps || 0) / 100).toFixed(1)}%`;

  function stopAutoPoll() {
    if (autoPollTimer) { clearInterval(autoPollTimer); autoPollTimer = null; }
    autoPollId = null;
  }

  // ---------------------------------------------------------------- Pure-SVG Charts
  function renderTrendSvg(snapshots, startingCents) {
    const pts = (snapshots || []).filter((s) => s && Number.isFinite(Number(s.total_value_cents)));
    if (!pts.length) {
      return '<div class="inv-chart-empty m s">No valuation snapshots yet. Approve the pretend-money portfolio or record/refresh market prices to plot its trend.</div>';
    }
    const W = 680; const H = 220; const padL = 68; const padR = 18; const padT = 18; const padB = 34;
    const plotW = W - padL - padR; const plotH = H - padT - padB;
    const vals = pts.map((p) => Number(p.total_value_cents));
    const base = Number(startingCents || vals[0] || 0);
    const minV = Math.min(...vals, base);
    const maxV = Math.max(...vals, base);
    const span = Math.max(100, maxV - minV);
    const lo = Math.max(0, minV - Math.round(span * 0.12));
    const hi = maxV + Math.round(span * 0.12);
    const yOf = (v) => padT + plotH - ((v - lo) / Math.max(1, hi - lo)) * plotH;
    const xOf = (i) => (pts.length === 1 ? padL + plotW / 2 : padL + (i / (pts.length - 1)) * plotW);

    const coords = pts.map((p, i) => [xOf(i), yOf(Number(p.total_value_cents)), p]);
    const linePath = coords.map((c, i) => `${i === 0 ? 'M' : 'L'}${c[0].toFixed(1)},${c[1].toFixed(1)}`).join(' ');
    const areaPath = coords.length > 1
      ? `${linePath} L${coords[coords.length - 1][0].toFixed(1)},${(padT + plotH).toFixed(1)} L${coords[0][0].toFixed(1)},${(padT + plotH).toFixed(1)} Z`
      : '';
    const lastVal = vals[vals.length - 1];
    const up = lastVal >= base;
    const stroke = up ? '#34d399' : '#ff5a5f';
    const fill = up ? 'rgba(52,211,153,0.16)' : 'rgba(255,90,95,0.16)';
    const baseY = yOf(base);

    const gridYs = [0, 0.33, 0.67, 1].map((t) => {
      const v = lo + (hi - lo) * (1 - t);
      const y = padT + plotH * t;
      return `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="#26282e" stroke-dasharray="3,4"/><text x="${padL - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" fill="#9a9fa9" font-size="11">${esc(usd(Math.round(v), 1))}</text>`;
    }).join('');

    const dots = coords.map(([x, y, p]) => {
      const tip = `${clock(p.recorded_at)} · ${usd(p.total_value_cents)} (${bpsPct(p.return_bps)}) · ${words(p.source)}`;
      return `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${coords.length > 30 ? 2.5 : 4}" fill="${stroke}" stroke="#0d0e11" stroke-width="1.5"><title>${esc(tip)}</title></circle>`;
    }).join('');

    const firstLbl = pts[0] ? clock(pts[0].recorded_at) : '';
    const lastLbl = pts[pts.length - 1] ? clock(pts[pts.length - 1].recorded_at) : '';
    return `<svg class="inv-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Portfolio value trend chart">
      ${gridYs}
      <line x1="${padL}" y1="${baseY.toFixed(1)}" x2="${W - padR}" y2="${baseY.toFixed(1)}" stroke="#5b9bff" stroke-width="1.2" stroke-dasharray="5,4"/>
      <text x="${W - padR}" y="${Math.max(12, baseY - 5).toFixed(1)}" text-anchor="end" fill="#5b9bff" font-size="10">Start ${esc(usd(base, 1))}</text>
      ${areaPath ? `<path d="${areaPath}" fill="${fill}"/>` : ''}
      <path d="${linePath}" fill="none" stroke="${stroke}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>
      ${dots}
      <text x="${padL}" y="${H - 8}" fill="#9a9fa9" font-size="11">${esc(firstLbl)}</text>
      <text x="${W - padR}" y="${H - 8}" text-anchor="end" fill="#9a9fa9" font-size="11">${esc(lastLbl)}</text>
    </svg>`;
  }

  function renderDonutSvg(items) {
    const clean = (items || []).filter((x) => Number(x.weight_bps || 0) > 0);
    if (!clean.length) return '<div class="inv-chart-empty m s">No allocation data yet.</div>';
    const cx = 92; const cy = 92; const r = 64; const circ = 2 * Math.PI * r;
    let acc = 0;
    const slices = clean.map((item, i) => {
      const frac = Math.min(1, Number(item.weight_bps) / 10000);
      const len = frac * circ;
      const offset = -acc * circ;
      acc += frac;
      const color = PALETTE[i % PALETTE.length];
      return `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${color}" stroke-width="24" stroke-dasharray="${len.toFixed(2)} ${(circ - len).toFixed(2)}" stroke-dashoffset="${offset.toFixed(2)}" transform="rotate(-90 ${cx} ${cy})"><title>${esc(words(item.label))}: ${wtPct(item.weight_bps)} (${usd(item.value_cents)})</title></circle>`;
    }).join('');
    const legend = clean.map((item, i) => `<div class="inv-leg"><span class="inv-sw" style="background:${PALETTE[i % PALETTE.length]}"></span><span class="t">${esc(words(item.label))}</span><span class="n">${esc(wtPct(item.weight_bps))}</span></div>`).join('');
    return `<div class="inv-donut-wrap"><svg width="184" height="184" viewBox="0 0 184 184" role="img" aria-label="Asset allocation chart"><circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#202227" stroke-width="24"/>${slices}<text x="${cx}" y="${cy - 2}" text-anchor="middle" fill="#f3f4f6" font-size="13" font-weight="600">${clean.length} slices</text><text x="${cx}" y="${cy + 15}" text-anchor="middle" fill="#9a9fa9" font-size="11">Allocation</text></svg><div class="inv-leg-list">${legend}</div></div>`;
  }

  function renderPerfBars(positions) {
    const active = (positions || []).filter((p) => Number(p.quantity_micros || 0) > 0 || Number(p.target_weight_bps || 0) > 0);
    if (!active.length) return '<div class="inv-chart-empty m s">No holdings yet.</div>';
    const maxAbs = Math.max(200, ...active.map((p) => Math.abs(Number(p.unrealized_pnl_bps || 0))));
    return `<div class="inv-bars">${active.map((p) => {
      const bps = Number(p.unrealized_pnl_bps || 0);
      const w = Math.max(4, Math.min(100, Math.round((Math.abs(bps) / maxAbs) * 100)));
      const cls = bps >= 0 ? 'pos' : 'neg';
      return `<div class="inv-barrow"><div class="inv-bar-sym"><b>${esc(p.symbol)}</b><span class="m s">${esc(words(p.asset_class))}</span></div><div class="inv-bar-track"><i class="${cls}" style="width:${w}%"></i></div><div class="inv-bar-val ${cls}">${esc(bpsPct(bps))} <span class="m s">(${esc(usd(p.unrealized_pnl_cents))})</span></div></div>`;
    }).join('')}</div>`;
  }

  function renderSparklineSvg(ticks) {
    const pts = (ticks || []).map((t) => Number(t.price_cents)).filter((v) => Number.isFinite(v) && v > 0);
    if (pts.length < 2) return '<span class="m s">—</span>';
    const W = 90; const H = 26;
    const lo = Math.min(...pts); const hi = Math.max(...pts);
    const span = Math.max(1, hi - lo);
    const d = pts.map((v, i) => {
      const x = 2 + (i / (pts.length - 1)) * (W - 4);
      const y = H - 3 - ((v - lo) / span) * (H - 6);
      return `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(' ');
    const color = pts[pts.length - 1] >= pts[0] ? '#34d399' : '#ff5a5f';
    return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true"><path d="${d}" fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  }

  // ---------------------------------------------------------------- Main Investment Page
  function render(main, portfolioId, M4) {
    const ov = S.d.investments || {};
    const depts = ov.departments || [];
    const portfolios = ov.portfolios || [];
    const connectors = ov.connectors || [];
    const selected = portfolioId
      ? portfolios.find((p) => p.portfolio.id === portfolioId)
      : portfolios[0];

    if (!selected || (autoPollId && autoPollId !== selected.portfolio.id)) {
      stopAutoPoll();
    }

    const deptsBanner = !ov.departments_ready
      ? card(`<div class="fl">${ico('chart', 'a')}<div class="t"><h2>Turn on your Investment departments</h2><p class="m s">Activates Investment Research, Portfolio Strategy, and Investment Risk, adds their HQ rooms, and staffs them so they can propose portfolios and track markets.</p></div>${btn('Activate & staff investment teams', { c: 'pri', act: 'invActivateDepts', scope: 'organization.write' })}</div>`)
      : '';

    const deptStrip = depts.length
      ? card(`<div class="sb"><h2>Investment departments</h2><span class="m s">Research → Portfolio Strategy → Investment Risk</span></div><div class="inv-dept-row">${depts.map((d) => `<button type="button" class="inv-dept-pill" data-go="people/departments/${enc(d.id)}"><b>${esc(d.name)}</b><span class="m s">${d.head_principal_id ? 'Head seated' : 'Needs head'}</span></button>`).join('')}</div>`)
      : '';

    const proposeCard = card(`<form data-form="invPropose" class="col">
      <h2>Propose a pretend-money portfolio</h2>
      <p class="m s">Your Investment departments draft a diversified stock, ETF, and crypto portfolio using pretend money to learn markets and refine strategy before any real funds are used.</p>
      <div class="g half">
        ${fld('Portfolio name', 'name', { ph: 'AI & Crypto Learning Fund', req: true })}
        ${fld('Starting pretend money', 'starting_cash_usd', { type: 'number', min: 100, step: '100', v: '100000', pre: '$', req: true })}
      </div>
      <div class="g half">
        ${fld('Risk style', 'risk_profile', { opts: [['conservative', 'Conservative'], ['balanced', 'Balanced'], ['growth', 'Growth'], ['aggressive', 'Aggressive']], v: 'balanced' })}
        ${fld('Markets', 'asset_focus', { opts: [['mixed', 'Stocks, ETFs & Crypto'], ['stocks', 'Stocks & ETFs only'], ['crypto', 'Crypto only']], v: 'mixed' })}
      </div>
      ${fld('Investment thesis or instructions', 'strategy_thesis', { lines: 2, ph: 'Focus on AI leaders, broad index ETFs, and BTC/ETH; keep drawdown under 12%.' })}
      ${fld('Specific tickers (optional, comma-separated)', 'symbols', { ph: 'SPY, QQQ, NVDA, AAPL, BTC-USD, ETH-USD' })}
      <p class="err" role="alert"></p>
      ${btn('Have investment teams propose portfolio', { c: 'pri wide', submit: true, scope: 'project.enroll' })}
    </form>`);

    if (!selected) {
      return hd('Investments & Paper-Trading Lab', 'Propose portfolios with pretend money, trend real-time values with graphs, refine strategy, then graduate proven portfolios to E*TRADE or crypto wallets.', M4('money/investments'))
        + two(col(deptsBanner, deptStrip, empty('No portfolios yet', 'Have your Investment departments propose a pretend-money portfolio on the right to start charting and learning markets.'), renderConnectorsCard(connectors, null)), col(proposeCard));
    }

    const p = selected.portfolio;
    const m = selected.metrics;
    const positions = selected.positions || [];
    const snaps = selected.snapshots || [];
    const trades = selected.trades || [];
    const learnings = selected.learnings || [];
    const poc = selected.poc_readiness || { checks: [], pct: 0, ready: false };
    const isPaper = p.mode === 'paper';
    const isProposed = p.status === 'proposed';
    const pollingOn = autoPollId === p.id && !!autoPollTimer;

    const portPicker = portfolios.length > 1
      ? `<div class="fl wrap">${portfolios.map((item) => `<button type="button" class="tog ${item.portfolio.id === p.id ? 'on' : ''}" data-go="money/investments/${enc(item.portfolio.id)}">${esc(item.portfolio.name)} (${item.portfolio.mode === 'live' ? 'Live' : 'Paper'})</button>`).join('')}</div>`
      : '';

    const kpis = `<div class="inv-kpi-grid">
      <div class="card"><span class="m s">${isPaper ? 'Pretend portfolio value' : 'Live portfolio value'}</span><div class="big">${esc(usd(m.total_value_cents))}</div><span class="s ${m.unrealized_pnl_cents >= 0 ? 'inv-up' : 'inv-dn'}">${esc(bpsPct(m.return_bps))} (${esc(usd(m.unrealized_pnl_cents))})</span></div>
      <div class="card"><span class="m s">Invested holdings</span><div class="big">${esc(usd(m.holdings_value_cents))}</div><span class="m s">${plural(positions.length, 'position')}</span></div>
      <div class="card"><span class="m s">${isPaper ? 'Pretend cash left' : 'Cash reserve'}</span><div class="big">${esc(usd(m.cash_cents))}</div><span class="m s">Started at ${esc(usd(m.starting_cash_cents, 1))}</span></div>
      <div class="card"><span class="m s">Max drawdown · PoC</span><div class="big">${esc((Number(m.max_drawdown_bps || 0) / 100).toFixed(2))}%</div><span class="m s">PoC ${poc.pct}% (${poc.passed_count}/${poc.total_checks})</span></div>
    </div>`;

    const actionBar = card(`<div class="sb wrap-gap">
      <div class="fl wrap">
        ${pill(isPaper ? 'Pretend money (Paper)' : 'Live-ready (Owner-gated)', isPaper ? 'a' : 'w')}
        ${pill(words(p.status), p.status === 'active' ? 'a' : 'w')}
        ${pill('Risk: ' + words(p.risk_review_status), p.risk_review_status === 'approved' ? 'a' : 'w')}
        ${pill('QC: ' + words(p.qc_status), p.qc_status === 'pass' ? 'a' : 'w')}
      </div>
      <div class="fl wrap">
        ${isProposed ? btn('Approve & fund pretend portfolio', { c: 'pri', act: 'invApprovePaper', arg: p.id, scope: 'project.enroll' }) : ''}
        ${btn('Refresh real-time prices', { c: 'ok', act: 'invRefreshQuotes', arg: p.id, scope: 'project.enroll' })}
        ${btn(pollingOn ? 'Auto-trend: ON (60s)' : 'Auto-trend (60s)', { act: 'invTogglePoll', arg: p.id, c: pollingOn ? 'ok' : '' })}
        ${btn('Record quote', { act: 'invManualQuote', arg: p.id, scope: 'project.enroll' })}
        ${btn('Trade (pretend)', { act: 'invPaperTrade', arg: p.id, scope: 'project.enroll', off: !isPaper })}
        ${btn('Refine & learn', { act: 'invRefine', arg: p.id, scope: 'project.enroll' })}
      </div>
    </div>${p.research_summary ? `<p class="m s gap">${esc(p.research_summary)}</p>` : ''}`);

    const trendCard = card(`<div class="sb"><h2>Portfolio value trend</h2><span class="m s">${plural(snaps.length, 'valuation point')} · real-time &amp; recorded quotes</span></div>${renderTrendSvg(snaps, m.starting_cash_cents)}`);

    const chartsPair = `<div class="g half inv-charts-2">
      ${card(`<h2>Asset allocation</h2><p class="m s">Actual weights across stocks, ETFs, crypto, and cash.</p>${renderDonutSvg(selected.allocation_breakdown)}`)}
      ${card(`<h2>Holding performance</h2><p class="m s">Unrealized gain or loss per symbol.</p>${renderPerfBars(positions)}`)}
    </div>`;

    const holdingsCard = card(`<div class="sb"><h2>Holdings &amp; price sparklines</h2><span class="m s">Target vs. actual allocation</span></div>`
      + (positions.length
        ? `<div class="inv-table-wrap"><table class="inv-table"><thead><tr><th>Symbol</th><th>Trend</th><th>Price</th><th>Qty</th><th>Value</th><th>Weight / Target</th><th>P&amp;L</th></tr></thead><tbody>${positions.map((pos) => {
          const pnlCls = Number(pos.unrealized_pnl_cents || 0) >= 0 ? 'inv-up' : 'inv-dn';
          return `<tr><td><b>${esc(pos.symbol)}</b><div class="m s">${esc(words(pos.asset_class))}</div></td><td>${renderSparklineSvg(pos.ticks)}</td><td class="n">${pos.last_price_cents ? esc(usd(pos.last_price_cents)) : '—'}<div class="m s">${esc(words(pos.last_price_source))}</div></td><td class="n">${esc(pos.quantity_display)}</td><td class="n">${esc(usd(pos.market_value_cents))}</td><td class="n">${esc(wtPct(pos.actual_weight_bps))} <span class="m s">/ ${esc(wtPct(pos.target_weight_bps))}</span></td><td class="n ${pnlCls}">${esc(bpsPct(pos.unrealized_pnl_bps))}<div class="s">${esc(usd(pos.unrealized_pnl_cents))}</div></td></tr>`;
        }).join('')}</tbody></table></div>`
        : '<p class="m s">No holdings yet.</p>'));

    const learningsCard = card(`<div class="sb"><h2>Market learning &amp; refinement log</h2>${btn('Run learning review', { c: 'ok', act: 'invRefine', arg: p.id, scope: 'project.enroll' })}</div>`
      + (learnings.length
        ? learnings.slice(0, 6).map((l) => `<div class="inv-learn"><div class="sb"><b>${esc(l.title)}</b><span class="m s">${esc(clock(l.created_at))} · Confidence ${l.confidence_score}%</span></div><p class="m s">${esc(l.observation)}</p><p class="s"><b>Refinement:</b> ${esc(l.adjustment)}</p></div>`).join('')
        : '<p class="m s gap">Refresh real-time values over time and run learning reviews so your investment departments document what works and refine allocations.</p>'));

    const tradesCard = card(`<h2>Trade ledger (${isPaper ? 'Pretend money' : 'Paper + Live'})</h2>`
      + (trades.length
        ? trades.slice(0, 10).map((t) => row(
          ico(t.mode === 'live' ? 'lock' : 'chart', t.mode === 'live' ? 'w' : 'a'),
          `${cap(t.side)} ${t.symbol} · ${usd(t.notional_cents)}`,
          `${t.mode === 'live' ? 'LIVE · ' : 'Paper · '}${words(t.status)} · ${clock(t.created_at)}${t.rationale ? ' · ' + t.rationale : ''}`,
          t.mode === 'live' && t.status === 'pending_live_approval'
            ? btn('Approve', { c: 'pri', act: 'invDecideLive', arg: `${t.id}|approved`, scope: 'company.pause' }) + btn('Reject', { c: 'stop', act: 'invDecideLive', arg: `${t.id}|rejected`, scope: 'company.pause' })
            : num(usd(t.price_cents)),
          { c: 'c' }
        )).join('')
        : '<p class="m s">No trades executed yet.</p>'));

    const pocCard = card(`<div class="sb"><h2>Proof-of-Concept gate for real money</h2>${pill(poc.ready ? 'PoC ready' : `${poc.passed_count}/${poc.total_checks} met`, poc.ready ? 'a' : 'w')}</div>
      <p class="m s">Portfolios start strictly with pretend money. Graduate to E*TRADE, stock brokers, or crypto wallets only after proof-of-concept passes Risk, QC, and your sign-off.</p>
      <div class="gap">${bar(poc.pct)}</div>
      <div class="gap">${(poc.checks || []).map((c) => kvh(c.label, pill(c.ok ? 'Passed' : 'Pending', c.ok ? 'a' : 'w'))).join('')}</div>
      <div class="fl wrap gap">
        ${btn('Run Risk review', { act: 'invRiskReview', arg: p.id, scope: 'project.enroll' })}
        ${btn('Run QC audit', { act: 'invQcAudit', arg: p.id, scope: 'project.enroll' })}
        ${isPaper ? btn('Graduate to live trading', { c: 'pri', act: 'invPromoteLive', arg: p.id, scope: 'company.pause', off: !poc.ready }) : btn('Propose live order', { c: 'pri', act: 'invLiveOrder', arg: p.id, scope: 'company.pause' })}
      </div>`);

    return hd(p.name, p.strategy_thesis || 'Paper-trading simulation and real-time market learning.', M4('money/investments'))
      + portPicker
      + kpis
      + two(
        col(deptsBanner, actionBar, trendCard, chartsPair, holdingsCard, learningsCard, tradesCard),
        col(deptStrip, pocCard, renderConnectorsCard(connectors, p), proposeCard)
      );
  }

  function renderConnectorsCard(connectors, selectedPortfolio) {
    const readyLabel = {
      credentials_missing: ['Needs vault keys', ''],
      configured_disabled: ['Keys set · Off', ''],
      sandbox_ready: ['Sandbox ready', 'a'],
      live_host_gate_locked: ['Live host gate off', 'w'],
      live_ready_owner_approval: ['Live ready (gated)', 'a'],
    };
    return card(`<div class="sb"><h2>Stock brokers &amp; crypto wallets</h2><span class="m s">Real money (PoC-gated)</span></div>
      <p class="m s">Store API credentials strictly in the local 0600 API Manager vault — never in the browser or database. All live orders require PoC graduation, dollar caps, and your per-order approval.</p>
      <div class="inv-conn-list gap">${(connectors || []).map((c) => {
        const st = readyLabel[c.readiness] || [words(c.readiness), ''];
        const missing = (c.vault_vars || []).filter((v) => !v.configured).map((v) => v.name);
        return `<div class="inv-conn-row">
          <div class="sb"><b>${esc(c.display_name)}</b>${pill(st[0], st[1])}</div>
          <div class="m s">${esc(words(c.kind))} · ${esc(c.environment)} · Max ${esc(usd(c.max_order_cents, 1))}/order · ${esc(usd(c.daily_limit_cents, 1))}/day</div>
          <div class="m s">${missing.length ? 'Vault keys needed: ' + esc(missing.join(', ')) : 'All vault keys configured ✓'}</div>
          <div class="fl gap">${btn('Configure', { act: 'invConfigConn', arg: c.id, scope: 'company.pause' })}${selectedPortfolio && selectedPortfolio.mode === 'live' && c.enabled ? btn('Live order', { c: 'ok', act: 'invLiveOrder', arg: `${selectedPortfolio.id}|${c.id}`, scope: 'company.pause' }) : ''}</div>
        </div>`;
      }).join('')}</div>`);
  }

  // ---------------------------------------------------------------- Actions & Forms
  acts.invActivateDepts = async () => {
    const r = await send('POST', 'investments/departments/activate', { staff_team: true, place_rooms: true });
    await changed(r.detail || 'Investment departments are open and staffed.');
  };

  forms.invPropose = async (v, f) => {
    const btnEl = f.querySelector('[type=submit]');
    btnEl.textContent = 'Proposing portfolio…';
    try {
      const r = await send('POST', 'investments/portfolios/propose', {
        name: v.name.trim(),
        strategy_thesis: v.strategy_thesis.trim(),
        risk_profile: v.risk_profile,
        asset_focus: v.asset_focus,
        starting_cash_usd: Number(v.starting_cash_usd || 100000),
        symbols: v.symbols ? v.symbols.split(',').map((s) => s.trim()).filter(Boolean) : undefined,
        use_live_model: true,
      });
      f.reset();
      f.classList.remove('dirty');
      await changed('Portfolio proposed in pretend-money mode.');
      if (r.portfolio && r.portfolio.id) go('money/investments/' + enc(r.portfolio.id));
    } finally {
      btnEl.textContent = 'Have investment teams propose portfolio';
    }
  };

  acts.invApprovePaper = async (id) => {
    await send('POST', `investments/portfolios/${enc(id)}/approve-paper`, { fetch_live_quotes: true });
    await changed('Pretend-money portfolio approved and funded.');
  };

  acts.invRefreshQuotes = async (id) => {
    const r = await send('POST', 'investments/quotes/refresh', { portfolio_id: id });
    await changed(r.detail || 'Quotes refreshed.');
  };

  acts.invTogglePoll = (id) => {
    if (autoPollTimer && autoPollId === id) {
      stopAutoPoll();
      toast('Auto-trend paused.');
      A.draw(false);
      return;
    }
    stopAutoPoll();
    autoPollId = id;
    autoPollTimer = setInterval(async () => {
      if (document.hidden || S.route[0] !== 'money' || S.route[1] !== 'investments') {
        stopAutoPoll();
        return;
      }
      try {
        await send('POST', 'investments/quotes/refresh', { portfolio_id: id });
        await A.refresh();
      } catch (_) { /* next tick */ }
    }, 60000);
    toast('Real-time auto-trend enabled (every 60s while viewing this page).');
    A.draw(false);
  };

  acts.invManualQuote = (id) => {
    const ov = S.d.investments || {};
    const port = (ov.portfolios || []).find((x) => x.portfolio.id === id);
    const syms = port ? (port.positions || []).map((p) => p.symbol) : [];
    dialog(`${dlgHead('Record market quote', 'Useful offline or for testing market scenarios. Stored cleanly as manual provenance.')}
      <form data-form="invManualQuote">
        <input type="hidden" name="portfolio_id" value="${esc(id)}"/>
        <div class="g half">
          ${fld('Symbol', 'symbol', { v: syms[0] || 'SPY', req: true, ph: 'NVDA or BTC-USD' })}
          ${fld('Price (USD)', 'price_usd', { type: 'number', min: 0.01, step: '0.01', pre: '$', req: true })}
        </div>
        ${dlgFoot('Save quote & update chart')}
      </form>`);
  };
  forms.invManualQuote = async (v) => {
    await send('POST', 'investments/quotes/manual', {
      portfolio_id: v.portfolio_id,
      source: 'manual',
      quotes: [{ symbol: v.symbol.trim().toUpperCase(), price_usd: Number(v.price_usd) }],
    });
    closeDialog();
    await changed('Quote recorded and trend chart updated.');
  };

  acts.invPaperTrade = (id) => {
    const ov = S.d.investments || {};
    const port = (ov.portfolios || []).find((x) => x.portfolio.id === id);
    const syms = port ? (port.positions || []).map((p) => p.symbol) : [];
    dialog(`${dlgHead('Pretend-money trade', 'Simulated buy or sell using paper cash only.')}
      <form data-form="invPaperTrade">
        <input type="hidden" name="portfolio_id" value="${esc(id)}"/>
        <div class="g half">
          ${fld('Side', 'side', { opts: [['buy', 'Buy'], ['sell', 'Sell']], v: 'buy' })}
          ${fld('Symbol', 'symbol', { v: syms[0] || 'NVDA', req: true, ph: 'SPY, AAPL, BTC-USD' })}
        </div>
        <div class="g half">
          ${fld('Amount (pretend USD)', 'notional_usd', { type: 'number', min: 1, step: '0.01', v: '2500', pre: '$', req: true })}
          ${fld('Override price (optional)', 'price_usd', { type: 'number', min: 0.01, step: '0.01', pre: '$', ph: 'Use latest quote' })}
        </div>
        ${fld('Rationale', 'rationale', { ph: 'Rebalancing toward target weight' })}
        ${dlgFoot('Execute pretend trade')}
      </form>`);
  };
  forms.invPaperTrade = async (v) => {
    const payload = {
      side: v.side,
      symbol: v.symbol.trim().toUpperCase(),
      notional_usd: Number(v.notional_usd),
      rationale: v.rationale.trim(),
    };
    if (v.price_usd) payload.price_usd = Number(v.price_usd);
    await send('POST', `investments/portfolios/${enc(v.portfolio_id)}/paper-trade`, payload);
    closeDialog();
    await changed('Pretend trade executed.');
  };

  acts.invRefine = (id) => {
    dialog(`${dlgHead('Run market learning & refinement', 'Research, Portfolio Strategy, and Risk analyze current trends and log strategy refinements.')}
      <form data-form="invRefine">
        <input type="hidden" name="portfolio_id" value="${esc(id)}"/>
        ${fld('Focus notes for the team (optional)', 'notes', { lines: 3, ph: 'Check if crypto weight is too volatile or if tech exposure should be trimmed.' })}
        ${dlgFoot('Run learning review')}
      </form>`);
  };
  forms.invRefine = async (v) => {
    await send('POST', `investments/portfolios/${enc(v.portfolio_id)}/refine`, { notes: v.notes.trim(), use_live_model: true });
    closeDialog();
    await changed('Market learning review logged.');
  };

  acts.invRiskReview = async (id) => {
    const r = await send('POST', `investments/portfolios/${enc(id)}/risk-review`, {});
    await changed(`Risk review: ${r.status}. ${r.notes || ''}`);
  };
  acts.invQcAudit = async (id) => {
    const r = await send('POST', `investments/portfolios/${enc(id)}/qc-audit`, {});
    await changed(`Quality Control audit: ${r.status}. ${r.notes || ''}`);
  };

  acts.invConfigConn = (cid) => {
    const ov = S.d.investments || {};
    const c = (ov.connectors || []).find((x) => x.id === cid);
    if (!c) return;
    dialog(`${dlgHead(`Configure ${c.display_name}`, c.notes)}
      <p class="m s">Required API Manager vault keys: <code>${esc((c.vault_vars || []).map((v) => v.name).join(', '))}</code></p>
      <form data-form="invConfigConn">
        <input type="hidden" name="connector_id" value="${esc(cid)}"/>
        <div class="g half">
          ${fld('Mode', 'environment', { opts: [['sandbox', 'Sandbox / Testnet'], ['live', 'Live (PoC-gated)']], v: c.environment })}
          ${fld('Enabled', 'enabled', { opts: [['1', 'Enabled'], ['0', 'Disabled']], v: c.enabled ? '1' : '0' })}
        </div>
        <div class="g half">
          ${fld('Max per order ($)', 'max_order_usd', { type: 'number', min: 0, step: '1', pre: '$', v: (c.max_order_cents / 100).toFixed(2), req: true })}
          ${fld('Daily cap ($)', 'daily_limit_usd', { type: 'number', min: 0, step: '1', pre: '$', v: (c.daily_limit_cents / 100).toFixed(2), req: true })}
        </div>
        ${fld('Account label / public wallet address (non-secret)', 'account_label', { v: (c.config && c.config.account_label) || '', ph: 'e.g. E*TRADE Individual or 0x... public address' })}
        ${dlgFoot('Save connector settings')}
      </form>`);
  };
  forms.invConfigConn = async (v) => {
    await send('POST', `investments/connectors/${enc(v.connector_id)}/configure`, {
      environment: v.environment,
      enabled: v.enabled === '1',
      max_order_usd: Number(v.max_order_usd || 100),
      daily_limit_usd: Number(v.daily_limit_usd || 500),
      config: v.account_label.trim() ? { account_label: v.account_label.trim() } : {},
    });
    closeDialog();
    await changed('Connector settings saved.');
  };

  acts.invPromoteLive = (id) => {
    const ov = S.d.investments || {};
    const conns = (ov.connectors || []).map((c) => [c.id, `${c.display_name} (${c.credentials_configured ? 'Vault keys ready' : 'Needs vault keys'})`]);
    dialog(`${dlgHead('Graduate portfolio to live trading', 'Requires all Proof-of-Concept gates passed and an enabled broker/wallet with vault keys.')}
      <form data-form="invPromoteLive">
        <input type="hidden" name="portfolio_id" value="${esc(id)}"/>
        ${fld('Broker or crypto wallet', 'connector_id', { opts: conns })}
        ${dlgFoot('Graduate to live mode')}
      </form>`);
  };
  forms.invPromoteLive = async (v) => {
    await send('POST', `investments/portfolios/${enc(v.portfolio_id)}/promote-live`, { connector_id: v.connector_id });
    closeDialog();
    await changed('Portfolio graduated to owner-gated live mode.');
  };

  acts.invLiveOrder = (arg) => {
    const [pid, preConn] = String(arg || '').split('|');
    const ov = S.d.investments || {};
    const conns = (ov.connectors || []).map((c) => [c.id, `${c.display_name} (${c.environment})`]);
    dialog(`${dlgHead('Propose owner-gated live order', 'Checked against PoC graduation, vault keys, per-order cap, and daily limit before queuing for your explicit approval.')}
      <form data-form="invLiveOrder">
        <input type="hidden" name="portfolio_id" value="${esc(pid)}"/>
        ${fld('Broker / wallet', 'connector_id', { opts: conns, v: preConn || '' })}
        <div class="g half">
          ${fld('Side', 'side', { opts: [['buy', 'Buy'], ['sell', 'Sell']], v: 'buy' })}
          ${fld('Symbol', 'symbol', { req: true, ph: 'SPY, AAPL, BTC-USD' })}
        </div>
        ${fld('Order amount (real USD)', 'notional_usd', { type: 'number', min: 1, step: '0.01', pre: '$', v: '50', req: true })}
        ${fld('Rationale', 'rationale', { req: true, ph: 'Matches graduated PoC allocation' })}
        ${dlgFoot('Queue for my approval')}
      </form>`);
  };
  forms.invLiveOrder = async (v) => {
    await send('POST', `investments/portfolios/${enc(v.portfolio_id)}/live-orders`, {
      connector_id: v.connector_id,
      side: v.side,
      symbol: v.symbol.trim().toUpperCase(),
      notional_usd: Number(v.notional_usd),
      rationale: v.rationale.trim(),
    });
    closeDialog();
    await changed('Live order queued for your explicit approval.');
  };

  acts.invDecideLive = async (arg) => {
    const [tid, decision] = arg.split('|');
    await send('POST', `investments/live-orders/${enc(tid)}/decide`, { decision });
    await changed(decision === 'approved' ? 'Live order approved.' : 'Live order rejected.');
  };

  global.FSAppInvestments = { render, stopAutoPoll };
})(window);
