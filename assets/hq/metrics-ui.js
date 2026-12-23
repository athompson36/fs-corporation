/* Event-Backed Office Metrics UI (Overall Office, Per-Department, Individual).
 * Renders honest confirmed-event scores + provenance counts (never invents state).
 */
(function (global) {
  'use strict';

  function createOfficeMetricsUI(opts) {
    const getHeaders = opts.getHeaders || (() => ({}));
    const onFocusDepartment = opts.onFocusDepartment || (() => {});
    const state = {
      periodDays: 30,
      view: 'overview', // 'overview' | 'departments' | 'employees'
      deptFilter: '',
      data: null,
    };

    const el = (id) => document.getElementById(id);

    function scoreColor(val) {
      if (val === null || val === undefined) return 'muted';
      if (val >= 85) return 'metric-good';
      if (val >= 65) return 'metric-mid';
      return 'metric-warn';
    }

    function fmtScore(val) {
      return (val === null || val === undefined) ? '—' : String(val);
    }

    function evidenceLine(ev) {
      if (!ev) return 'Baseline (0 confirmed events)';
      const parts = [];
      if (ev.tasks_total) parts.push(`${ev.tasks_accepted}/${ev.tasks_total} tasks`);
      if (ev.qc_total) parts.push(`${ev.qc_pass}/${ev.qc_total} QC pass`);
      if (ev.cross_dept_total) parts.push(`${ev.cross_dept_completed}/${ev.cross_dept_total} handoffs`);
      if (ev.meetings_spoken) parts.push(`${ev.meetings_spoken} boardroom turns`);
      if (ev.interactions_count) parts.push(`${ev.interactions_count} interactions`);
      if (ev.reviews_count) parts.push(`${ev.reviews_count} reviews`);
      if (ev.dispatches_overdue) parts.push(`${ev.dispatches_overdue} overdue`);
      return parts.length ? parts.join(' · ') : 'Baseline (0 confirmed events yet)';
    }

    function trendLabel(trend) {
      if (trend === 'improving') return '↑ Improving';
      if (trend === 'declining') return '↓ Declining';
      if (trend === 'stable') return '→ Stable';
      return '○ Baseline';
    }

    function updateTopBadges(overall) {
      const hPill = el('hq-harmony-pill');
      const ePill = el('hq-efficiency-pill');
      if (hPill) {
        hPill.textContent = overall && overall.harmony !== null
          ? `Harmony ${overall.harmony}`
          : 'Harmony —';
      }
      if (ePill) {
        ePill.textContent = overall && overall.efficiency !== null
          ? `Efficiency ${overall.efficiency}`
          : 'Efficiency —';
      }
    }

    function render() {
      const data = state.data;
      if (!data) return;
      const overall = data.overall || {};
      updateTopBadges(overall);

      const kpiWrap = el('office-metrics-kpis');
      if (kpiWrap) {
        kpiWrap.replaceChildren();
        const cards = [
          { label: 'Office Health', val: overall.health_index, sub: overall.status === 'measured' ? `${overall.data_points} confirmed signals` : 'Baseline — awaiting confirmed work' },
          { label: 'Harmony', val: overall.harmony, sub: `${overall.evidence?.cross_dept_completed || 0}/${overall.evidence?.cross_dept_total || 0} handoffs · ${overall.evidence?.meetings_spoken || 0} turns` },
          { label: 'Efficiency', val: overall.efficiency, sub: `${overall.evidence?.tasks_accepted || 0}/${overall.evidence?.tasks_total || 0} tasks · ${overall.evidence?.dispatches_overdue || 0} overdue` },
          { label: 'Quality', val: overall.quality, sub: `${overall.evidence?.qc_pass || 0}/${overall.evidence?.qc_total || 0} independent QC passes` },
          { label: 'Readiness', val: overall.readiness, sub: `${overall.seated_departments || 0}/${overall.total_departments || 0} heads · ${overall.active_employees || 0} active staff` },
        ];
        cards.forEach((c) => {
          const card = document.createElement('div');
          card.className = 'om-kpi-card';
          const lbl = document.createElement('div');
          lbl.className = 'om-kpi-label';
          lbl.textContent = c.label;
          const valRow = document.createElement('div');
          valRow.className = 'om-kpi-val ' + scoreColor(c.val);
          valRow.textContent = fmtScore(c.val);
          if (c.val !== null && c.val !== undefined) {
            const denom = document.createElement('span');
            denom.className = 'om-kpi-denom';
            denom.textContent = '/100';
            valRow.appendChild(denom);
          }
          const sub = document.createElement('div');
          sub.className = 'om-kpi-sub';
          sub.textContent = c.sub;
          card.append(lbl, valRow, sub);
          kpiWrap.appendChild(card);
        });
      }

      // Populate department filter select
      const deptFilter = el('office-metrics-dept-filter');
      if (deptFilter) {
        const cur = deptFilter.value;
        deptFilter.replaceChildren(
          new Option('All departments', ''),
          ...(data.departments || []).map((d) => new Option(d.name, d.department_id))
        );
        if ([...deptFilter.options].some((o) => o.value === cur)) deptFilter.value = cur;
      }

      const deptList = el('office-metrics-depts');
      if (deptList) {
        deptList.replaceChildren();
        const depts = data.departments || [];
        if (!depts.length) {
          const empty = document.createElement('p');
          empty.className = 'muted';
          empty.textContent = 'No departments configured yet.';
          deptList.appendChild(empty);
        } else {
          depts.forEach((d) => {
            const row = document.createElement('div');
            row.className = 'om-entity-row';
            row.tabIndex = 0;
            row.setAttribute('role', 'button');
            row.title = 'Click to view in 3D HQ';
            row.addEventListener('click', () => onFocusDepartment(d.department_id));
            row.addEventListener('keydown', (e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                onFocusDepartment(d.department_id);
              }
            });

            const left = document.createElement('div');
            left.className = 'om-entity-info';
            const name = document.createElement('strong');
            name.textContent = d.name;
            const meta = document.createElement('span');
            meta.className = 'muted';
            meta.textContent = ` · ${d.head_principal_id ? 'Head seated' : 'Vacant head'} · ${d.staff_count} staff`;
            const evEl = document.createElement('div');
            evEl.className = 'om-entity-ev';
            evEl.textContent = evidenceLine(d.evidence);
            left.append(name, meta, evEl);

            const scores = document.createElement('div');
            scores.className = 'om-entity-scores';
            [
              ['Harm', d.harmony],
              ['Eff', d.efficiency],
              ['Qual', d.quality],
              ['Ready', d.readiness],
            ].forEach(([k, v]) => {
              const chip = document.createElement('span');
              chip.className = 'om-mini-score ' + scoreColor(v);
              chip.innerHTML = `<small>${k}</small><strong>${fmtScore(v)}</strong>`;
              scores.appendChild(chip);
            });

            row.append(left, scores);
            deptList.appendChild(row);
          });
        }
      }

      const empList = el('office-metrics-staff');
      if (empList) {
        empList.replaceChildren();
        const emps = (data.employees || []).filter(
          (e) => !state.deptFilter || e.department_id === state.deptFilter
        );
        if (!emps.length) {
          const empty = document.createElement('p');
          empty.className = 'muted';
          empty.textContent = state.deptFilter
            ? 'No staff in the selected department yet.'
            : 'No hired employees yet — hire staff in AI Recruiting Office to track individual metrics.';
          empList.appendChild(empty);
        } else {
          emps.forEach((e) => {
            const row = document.createElement('div');
            row.className = 'om-entity-row';

            const left = document.createElement('div');
            left.className = 'om-entity-info';
            const name = document.createElement('strong');
            name.textContent = e.display_name || e.employee_id;
            const role = document.createElement('span');
            role.className = 'desk-badge neutral';
            role.style.marginLeft = '0.4rem';
            role.textContent = e.position_id;
            const evEl = document.createElement('div');
            evEl.className = 'om-entity-ev';
            evEl.textContent = `${trendLabel(e.trend)} · ${evidenceLine(e.evidence)}`;
            left.append(name, role, evEl);

            const scores = document.createElement('div');
            scores.className = 'om-entity-scores';
            [
              ['Harm', e.harmony],
              ['Eff', e.efficiency],
              ['Qual', e.quality],
            ].forEach(([k, v]) => {
              const chip = document.createElement('span');
              chip.className = 'om-mini-score ' + scoreColor(v);
              chip.innerHTML = `<small>${k}</small><strong>${fmtScore(v)}</strong>`;
              scores.appendChild(chip);
            });

            row.append(left, scores);
            empList.appendChild(row);
          });
        }
      }

      // Toggle visible panes by active sub-tab
      const deptPane = el('office-metrics-depts-pane');
      const staffPane = el('office-metrics-staff-pane');
      if (deptPane) deptPane.hidden = state.view === 'employees';
      if (staffPane) staffPane.hidden = state.view === 'departments';
    }

    async function refresh() {
      const status = el('office-metrics-status');
      try {
        const res = await fetch(
          `/api/v1/metrics/office?period_days=${encodeURIComponent(state.periodDays)}`,
          { headers: getHeaders() }
        );
        if (!res.ok) throw new Error('Metrics unavailable');
        state.data = await res.json();
        if (status) {
          status.textContent = `Confirmed persisted events · window: ${state.periodDays > 0 ? state.periodDays + ' days' : 'all time'}`;
        }
        render();
      } catch (err) {
        if (status) status.textContent = err.message;
      }
    }

    function bind() {
      const winSel = el('office-metrics-window');
      if (winSel) {
        winSel.addEventListener('change', () => {
          state.periodDays = Number(winSel.value);
          refresh();
        });
      }
      const deptSel = el('office-metrics-dept-filter');
      if (deptSel) {
        deptSel.addEventListener('change', () => {
          state.deptFilter = deptSel.value;
          render();
        });
      }
      document.querySelectorAll('[data-om-view]').forEach((btn) => {
        btn.addEventListener('click', () => {
          state.view = btn.dataset.omView || 'overview';
          document.querySelectorAll('[data-om-view]').forEach((b) =>
            b.classList.toggle('active', b === btn)
          );
          render();
        });
      });
      const refreshBtn = el('office-metrics-refresh');
      if (refreshBtn) refreshBtn.addEventListener('click', refresh);
    }

    bind();
    return { refresh, getData: () => state.data };
  }

  global.createOfficeMetricsUI = createOfficeMetricsUI;
})(window);
