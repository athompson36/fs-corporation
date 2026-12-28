/* FS-Corporation — Interactive Corporate World Engine (Isometric + 2D Plan + Architect + Sprite Studio + Live SSE).
 * Strict projection of confirmed persisted events and floorplan/organization/activity records.
 * Never invents rooms, workers, occupancy, or activity.
 */
(function (global) {
  'use strict';

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const ISO_TILE_W = 70;
  const ISO_TILE_H = 35;
  const ISO_WALL_ACTIVE = 22;
  const ISO_WALL_PLANNED = 10;

  function el(tag, attrs, parent) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach((k) => {
        if (attrs[k] !== undefined && attrs[k] !== null) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (parent) parent.appendChild(node);
    return node;
  }

  function enableActivation(node, handler, label) {
    node.setAttribute('tabindex', '0');
    node.setAttribute('role', 'button');
    if (label) node.setAttribute('aria-label', label);
    node.addEventListener('click', handler);
    node.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        handler(event);
      }
    });
  }

  function colLabel(index) {
    let n = index;
    let out = '';
    do {
      out = String.fromCharCode(65 + (n % 26)) + out;
      n = Math.floor(n / 26) - 1;
    } while (n >= 0);
    return out;
  }

  function createWorldEngine(opts) {
    const state = {
      data: null,
      activity: [],
      spriteSets: [],
      mode: (document.getElementById('hq-3d-canvas') && global.FSWorld3D) ? '3d' : 'iso', // '3d' | 'iso' | 'plan' | 'list'
      selectedFloorplanId: null,
      selectedRoomId: null,
      selectedWorkerId: null,
      architectOpen: false,
      architectTool: 'inspect', // 'inspect' | 'add' | 'move'
      movingRoomId: null,
      showFurniture: true,
      showWorkers: true,
      showActivity: true,
      showGrid: true,
      showLabels: true,
      lighting3d: 'cosmic',
      preset3d: 'orbit',
      reducedMotion: window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches,
      orgWriteEnabled: false,
      camera: { iso: { x: 0, y: 0, scale: 1 }, plan: { x: 0, y: 0, scale: 1 } },
      drag: null,
      sseAbort: null,
      sseConnected: false,
      sseReconnectTimer: null,
      unloading: false,
      lastEventCursor: 0,
      reloadTimer: null,
      lastDataAt: 0,
      roomCenters: { iso: new Map(), plan: new Map() },
      roomByDept: new Map(),
      departments: [],
      stageSize: 'standard', // 'compact' | 'standard' | 'theater'
      hudMode: null, // null | 'room' | 'worker'
      hudRoomId: null,
      hudWorkerId: null,
      recentEvents: [],
    };

    const getHeaders = opts.getHeaders || (() => ({}));
    const onOpenRoom = opts.onOpenRoom || (() => {});
    const onOpenWorker = opts.onOpenWorker || (() => {});
    const onReloadAll = opts.onReloadAll || (() => {});
    // The owner app shows rooms and people on its own pages. It returns true when it has taken the click.
    const appTakes = (kind, id) => Boolean(global.FSAppOpen && global.FSAppOpen(kind, id));
    const onOrgWriteRevoked = opts.onOrgWriteRevoked || (() => {});

    const stageEl = document.getElementById('hq-stage');
    const stageResizer = document.getElementById('hq-stage-resizer');
    const canvas3d = document.getElementById('hq-3d-canvas');
    const controls3dEl = document.getElementById('hq-3d-controls');
    const isoSvg = document.getElementById('iso');
    const floorSvg = document.getElementById('floor');
    const roomListEl = document.getElementById('room-list');
    const tooltipEl = document.getElementById('hq-tooltip');
    const minimapSvg = document.getElementById('hq-minimap-svg');
    const floorSelect = document.getElementById('hq-floor-select');
    const liveDot = document.getElementById('hq-live-dot');
    const liveText = document.getElementById('hq-live-text');
    const tickerEl = document.getElementById('hq-ticker-event');
    const tickerStatsEl = document.getElementById('hq-ticker-stats');
    const architectPanel = document.getElementById('hq-architect-panel');
    const architectStatus = document.getElementById('hq-architect-status');
    const architectToggle = document.getElementById('hq-architect-toggle');
    const roomHudEl = document.getElementById('hq-3d-room-hud');
    const workerHudEl = document.getElementById('hq-3d-worker-hud');
    const liveFeedEl = document.getElementById('hq-3d-live-feed');
    const liveFeedListEl = document.getElementById('hq-3d-live-feed-list');

    const audioToggleBtn = document.getElementById('hq-audio-toggle');
    const audioMixerBtn = document.getElementById('hq-audio-mixer-btn');
    const audioPopoverEl = document.getElementById('hq-audio-popover');
    const audioPopoverCloseBtn = document.getElementById('hq-audio-popover-close');
    const audioSfxChk = document.getElementById('hq-sfx-enabled');
    const audioVoiceChk = document.getElementById('hq-voice-enabled');
    const audioVolRange = document.getElementById('hq-audio-volume');
    const audioVolVal = document.getElementById('hq-audio-volume-val');
    const audioSkipBtn = document.getElementById('hq-voice-skip-btn');
    const audioStopBtn = document.getElementById('hq-voice-stop-btn');
    const audioCastListEl = document.getElementById('hq-audio-cast-list');

    function renderAudioControls(aState) {
      const st = aState || (global.FSHqAudio && global.FSHqAudio.getState());
      if (!st) return;
      if (audioToggleBtn) {
        audioToggleBtn.classList.toggle('is-muted', Boolean(st.muted));
        audioToggleBtn.classList.toggle('is-speaking', Boolean(!st.muted && st.speaking));
        audioToggleBtn.setAttribute('aria-pressed', String(Boolean(st.muted)));
        if (st.muted) {
          audioToggleBtn.textContent = '🔇 Muted';
        } else if (st.speaking) {
          const shortSpeaker = String(st.speaking.name || 'Staff').split(' ')[0];
          audioToggleBtn.textContent = `🔊 ${shortSpeaker}…`;
        } else {
          audioToggleBtn.textContent = '🔊 Sound On';
        }
      }
      if (audioSfxChk) audioSfxChk.checked = Boolean(st.sfxEnabled);
      if (audioVoiceChk) audioVoiceChk.checked = Boolean(st.voiceEnabled);
      if (audioVolRange) audioVolRange.value = String(Math.round((st.volume ?? 0.75) * 100));
      if (audioVolVal) audioVolVal.textContent = `${Math.round((st.volume ?? 0.75) * 100)}%`;
      if (audioSkipBtn) audioSkipBtn.disabled = !st.speaking && !st.queueLength;
      if (audioStopBtn) audioStopBtn.disabled = !st.speaking && !st.queueLength;

      if (audioCastListEl && audioPopoverEl && !audioPopoverEl.hidden) {
        const cast = st.cast || [];
        const sysVoices = (global.FSHqAudio && global.FSHqAudio.getAvailableVoices()) || [];
        audioCastListEl.innerHTML = '';
        if (!cast.length) {
          const empty = document.createElement('span');
          empty.className = 'muted';
          empty.textContent = 'Hire or staff employees to assign unique voices.';
          audioCastListEl.appendChild(empty);
        } else {
          cast.forEach((p) => {
            const row = document.createElement('div');
            row.className = 'hq-voice-cast-row' + (st.speaking && st.speaking.employeeId === p.employeeId ? ' is-speaking' : '');
            const meta = document.createElement('div');
            meta.className = 'hq-voice-cast-meta';
            const nm = document.createElement('strong');
            nm.textContent = (st.speaking && st.speaking.employeeId === p.employeeId ? '🔊 ' : '') + p.displayName;
            const sub = document.createElement('small');
            sub.textContent = `${p.voiceName} · pitch ${p.pitch.toFixed(2)} · rate ${p.rate.toFixed(2)}`;
            meta.append(nm, sub);

            const testBtn = document.createElement('button');
            testBtn.type = 'button';
            testBtn.className = 'chip';
            testBtn.style.padding = '0.16rem 0.48rem';
            testBtn.style.fontSize = '0.7rem';
            testBtn.textContent = '▶ Test';
            testBtn.addEventListener('click', () => {
              if (!global.FSHqAudio) return;
              if (global.FSHqAudio.getState().muted) global.FSHqAudio.setMuted(false);
              global.FSHqAudio.speakEmployee({
                employeeId: p.employeeId,
                name: p.displayName,
                departmentId: p.departmentId,
                text: `Hello, this is ${p.displayName}. Ready to collaborate in the 3D campus.`,
                force: true,
                interrupt: true,
              });
            });
            row.append(meta, testBtn);

            if (sysVoices.length > 1) {
              const sel = document.createElement('select');
              sel.className = 'hq-voice-cast-select';
              sel.setAttribute('aria-label', `Voice for ${p.displayName}`);
              const autoOpt = document.createElement('option');
              autoOpt.value = '';
              autoOpt.textContent = `Auto (${p.voiceName})`;
              sel.appendChild(autoOpt);
              sysVoices.forEach((v) => {
                const o = document.createElement('option');
                o.value = v.voiceURI;
                o.textContent = `${v.name} (${v.lang})`;
                if (p.customized && p.voiceURI === v.voiceURI) o.selected = true;
                sel.appendChild(o);
              });
              sel.addEventListener('change', () => {
                global.FSHqAudio.setCustomVoice(p.employeeId, sel.value);
              });
              row.appendChild(sel);
            }
            audioCastListEl.appendChild(row);
          });
        }
      }
    }

    if (global.FSHqAudio) {
      global.FSHqAudio.subscribe(renderAudioControls);
      global.FSHqAudio.onSpeakStart((entry) => {
        if (world3d && world3d.setActiveSpeaker) world3d.setActiveSpeaker(entry.employeeId);
        if (world3d && world3d.setWorkerBubble && entry.employeeId && entry.text) {
          world3d.setWorkerBubble(entry.employeeId, entry.text, Math.max(9000, entry.spokenText.length * 75), Boolean(entry.meeting));
        }
      });
      global.FSHqAudio.onSpeakEnd(() => {
        if (world3d && world3d.setActiveSpeaker) world3d.setActiveSpeaker(null);
      });
    }

    let world3d = null;
    if (canvas3d && global.FSWorld3D) {
      world3d = global.FSWorld3D.create({
        canvas: canvas3d,
        onSelectRoom: (room) => handleRoomSelect(room),
        onSelectWorker: (worker) => {
          state.selectedWorkerId = worker.employee_id;
          if (appTakes('person', worker.employee_id)) return;
          if (state.mode === '3d') {
            open3DWorkerHud(worker.employee_id);
          } else {
            onOpenWorker(worker.employee_id);
          }
        },
        onArchitectCell: (gx, gy) => handleEmptyCellClick(gx, gy),
        onHoverInfo: (hit, ev) => {
          if (!hit) {
            hideTooltip();
            return;
          }
          if (hit.kind === 'worker') {
            const w = hit.worker;
            showTooltip(ev, w.display_name || w.employee_id, [
              w.position_id || 'Staff',
              w.sprite ? `Sprite: ${w.sprite.sprite_set} (${w.sprite.palette || 'cosmic'})` : 'Sprite: neutral placeholder',
              'Click to focus & talk directly',
            ]);
          } else if (hit.kind === 'room') {
            const r = hit.room;
            const { byRoom } = sessionsByRoomAndWorker();
            const rSess = byRoom.get(r.id) || [];
            showTooltip(ev, r.label || r.room_type || r.id, [
              `Type: ${r.room_type || 'room'} · ${r.width || 1}×${r.height || 1} · cap ${r.capacity ?? 0}`,
              `Staff: ${(r.workers || []).length} · Active sessions: ${rSess.length}`,
              'Click to zoom in & view live meetings / staff',
            ]);
          } else if (hit.kind === 'cell') {
            showTooltip(ev, `Grid cell ${colLabel(hit.gx)}${hit.gy + 1}`, [
              `Coordinates (${hit.gx}, ${hit.gy})`,
              state.architectTool === 'move' ? 'Click to relocate selected room here' : 'Click to select for new room',
            ]);
          }
        },
      });
    }

    function pushLiveEvent(ev) {
      if (!ev || !ev.kind) return;
      state.recentEvents.unshift(ev);
      if (state.recentEvents.length > 8) state.recentEvents.length = 8;
      renderLiveFeed();
    }

    function renderLiveFeed() {
      if (!liveFeedListEl) return;
      liveFeedListEl.innerHTML = '';
      if (!state.recentEvents.length) {
        const li = document.createElement('li');
        li.className = 'muted';
        li.textContent = 'Standing by for live business events…';
        liveFeedListEl.appendChild(li);
        return;
      }
      state.recentEvents.slice(0, 6).forEach((ev) => {
        const li = document.createElement('li');
        const ts = ev.at ? String(ev.at).slice(11, 19) : '';
        const detail = ev.kind + (ev.room_id ? (' · ' + String(ev.room_id).slice(0, 8)) : '');
        li.textContent = (ts ? `[${ts}] ` : '') + detail;
        li.title = `${ev.kind} @ ${ev.at || ''}`;
        liveFeedListEl.appendChild(li);
      });
    }

    function syncStageHudClass() {
      if (!stageEl) return;
      const open = (roomHudEl && !roomHudEl.hidden) || (workerHudEl && !workerHudEl.hidden);
      stageEl.classList.toggle('has-hud-open', !!open);
    }

    function close3DHuds(alsoExitZoom) {
      state.hudMode = null;
      state.hudRoomId = null;
      state.hudWorkerId = null;
      if (roomHudEl) roomHudEl.hidden = true;
      if (workerHudEl) workerHudEl.hidden = true;
      syncStageHudClass();
      if (alsoExitZoom && world3d) {
        world3d.exitZoom();
      }
    }

    async function open3DRoomHud(roomId) {
      if (global.FSHqAudio) global.FSHqAudio.playEffect('ui_click');
      if (!roomHudEl) {
        onOpenRoom(roomId);
        return;
      }
      window.dispatchEvent(new Event('hq-hide-meeting'));
      state.hudMode = 'room';
      state.hudRoomId = roomId;
      state.hudWorkerId = null;
      if (workerHudEl) workerHudEl.hidden = true;
      roomHudEl.hidden = false;
      syncStageHudClass();
      roomHudEl.innerHTML = '<div class="hq-3d-hud-head"><div><h3>Loading room…</h3><div class="hq-3d-hud-sub">Fetching live meetings &amp; work</div></div><button type="button" class="chip" data-hud-exit="1">← Campus</button></div><div class="hq-3d-hud-body"><span class="muted">Loading confirmed room telemetry…</span></div>';
      const exitBtn0 = roomHudEl.querySelector('[data-hud-exit]');
      if (exitBtn0) exitBtn0.addEventListener('click', () => close3DHuds(true));

      try {
        const res = await fetch('/api/v1/headquarters/rooms/' + encodeURIComponent(roomId), {
          headers: getHeaders(),
          credentials: 'same-origin',
        });
        const detail = await res.json();
        if (!res.ok) throw new Error(detail.detail || 'Room not found');
        render3DRoomHudContent(detail);
      } catch (err) {
        roomHudEl.innerHTML = '';
        const head = document.createElement('div');
        head.className = 'hq-3d-hud-head';
        head.innerHTML = '<div><h3>Room unavailable</h3></div>';
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'chip';
        btn.textContent = '← Campus';
        btn.addEventListener('click', () => close3DHuds(true));
        head.appendChild(btn);
        const body = document.createElement('div');
        body.className = 'hq-3d-hud-body';
        body.textContent = err.message || String(err);
        roomHudEl.appendChild(head);
        roomHudEl.appendChild(body);
      }
    }

    function render3DRoomHudContent(detail) {
      if (!roomHudEl) return;
      roomHudEl.innerHTML = '';
      const r = detail.room || {};
      const head = document.createElement('div');
      head.className = 'hq-3d-hud-head';
      const titleWrap = document.createElement('div');
      const h3 = document.createElement('h3');
      h3.textContent = r.label || r.room_type || r.id || 'Room';
      const sub = document.createElement('div');
      sub.className = 'hq-3d-hud-sub';
      sub.textContent = `${r.room_type || 'workspace'} · ${r.status || 'active'}` + (r.department_id ? ` · ${r.department_id}` : '');
      titleWrap.appendChild(h3);
      titleWrap.appendChild(sub);
      head.appendChild(titleWrap);

      const headBtns = document.createElement('div');
      headBtns.className = 'row';
      headBtns.style.margin = '0';
      const backBtn = document.createElement('button');
      backBtn.type = 'button';
      backBtn.className = 'chip active';
      backBtn.id = 'hq-3d-exit-zoom';
      backBtn.textContent = '← Campus';
      backBtn.addEventListener('click', () => close3DHuds(true));
      headBtns.appendChild(backBtn);
      head.appendChild(headBtns);
      roomHudEl.appendChild(head);

      const body = document.createElement('div');
      body.className = 'hq-3d-hud-body';

      // Mission & AI Model summary
      if (detail.purpose) {
        const p = document.createElement('p');
        p.className = 'muted';
        p.style.margin = '0';
        p.style.fontSize = '0.79rem';
        p.textContent = detail.purpose;
        body.appendChild(p);
      }
      const models = detail.model_assignments || detail.models || [];
      const metaRow = document.createElement('div');
      metaRow.className = 'hq-trait-row';
      const seatLabel = r.seat ? `Head: ${r.seat.principal_id || r.seat.status}` : 'Shared room';
      const seatPill = document.createElement('span');
      seatPill.className = 'hq-trait-pill';
      seatPill.textContent = seatLabel;
      metaRow.appendChild(seatPill);
      if (models.length) {
        const mPill = document.createElement('span');
        mPill.className = 'hq-trait-pill is-skill';
        mPill.textContent = 'AI: ' + models.map((m) => m.profile_id).slice(0, 2).join(', ');
        metaRow.appendChild(mPill);
      }
      body.appendChild(metaRow);

      // 1. Live Meetings & Collaborations
      const meetWrap = document.createElement('div');
      const meetTitle = document.createElement('div');
      meetTitle.className = 'hq-3d-hud-section-title';
      meetTitle.textContent = 'Live Meetings & Collaborations';
      meetWrap.appendChild(meetTitle);
      if (detail.room_type === 'boardroom' || detail.room?.room_type === 'boardroom') {
        const watch = document.createElement('button');
        watch.className = 'chip';
        watch.textContent = 'Open discussion & history';
        watch.onclick = () => window.dispatchEvent(new Event('hq-watch-meeting'));
        meetWrap.append(watch);
      }
      const meetings = detail.meetings || [];
      if (!meetings.length) {
        const empty = document.createElement('div');
        empty.className = 'muted';
        empty.style.fontSize = '0.78rem';
        empty.textContent = 'No active meetings in this room right now.';
        meetWrap.appendChild(empty);
      } else {
        meetings.forEach((m) => {
          const card = document.createElement('div');
          card.className = 'hq-meeting-card';
          card.style.marginBottom = '0.35rem';
          const st = document.createElement('strong');
          st.textContent = m.title || m.subject || m.kind || 'Meeting';
          const d = document.createElement('div');
          d.className = 'muted';
          d.style.fontSize = '0.75rem';
          d.textContent = [
            m.status ? `Status: ${m.status}` : '',
            m.participants && m.participants.length ? `Participants: ${m.participants.join(', ')}` : '',
            m.summary || m.brief || '',
          ].filter(Boolean).join(' · ');
          card.appendChild(st);
          card.appendChild(d);
          meetWrap.appendChild(card);
        });
      }
      body.appendChild(meetWrap);

      // 2. Active Work & Tasks
      const taskWrap = document.createElement('div');
      const taskTitle = document.createElement('div');
      taskTitle.className = 'hq-3d-hud-section-title';
      taskTitle.textContent = 'Current Work & Tasks';
      taskWrap.appendChild(taskTitle);
      const tasks = detail.tasks || [];
      if (!tasks.length) {
        const empty = document.createElement('div');
        empty.className = 'muted';
        empty.style.fontSize = '0.78rem';
        empty.textContent = 'No persisted tasks queued in this room.';
        taskWrap.appendChild(empty);
      } else {
        tasks.slice(0, 6).forEach((t) => {
          const card = document.createElement('div');
          card.className = 'hq-hud-task-card';
          card.style.marginBottom = '0.3rem';
          card.textContent = `${t.id} · ${t.action || 'task'} [${t.status}]` + (t.project_id ? ` · ${t.project_id}` : '');
          taskWrap.appendChild(card);
        });
      }
      body.appendChild(taskWrap);

      // 3. Employees in Room — Click to focus & talk directly!
      const staffWrap = document.createElement('div');
      const staffTitle = document.createElement('div');
      staffTitle.className = 'hq-3d-hud-section-title';
      staffTitle.textContent = `Employees in Room (${(detail.staff || []).length}) — Click to interact`;
      staffWrap.appendChild(staffTitle);
      const staff = detail.staff || [];
      if (!staff.length) {
        const empty = document.createElement('div');
        empty.className = 'muted';
        empty.style.fontSize = '0.78rem';
        empty.textContent = 'No employees seated here yet. Hire via AI Recruiting Office!';
        staffWrap.appendChild(empty);
      } else {
        staff.forEach((member) => {
          const card = document.createElement('div');
          card.className = 'hq-hud-staff-card';
          card.style.marginBottom = '0.35rem';
          card.setAttribute('data-hud-employee-id', member.id);

          const info = document.createElement('div');
          info.className = 'hq-hud-staff-info';
          if (global.FSWorldSprites) {
            info.appendChild(global.FSWorldSprites.renderPortraitSvg({
              employee_id: member.id,
              display_name: member.display_name,
              sprite: member.sprite || null,
            }, { size: 34, reducedMotion: true }));
          }
          const txt = document.createElement('div');
          txt.style.minWidth = '0';
          const nm = document.createElement('div');
          nm.className = 'hq-hud-staff-name';
          nm.textContent = member.display_name || member.id;
          const pos = document.createElement('div');
          pos.className = 'muted';
          pos.style.fontSize = '0.72rem';
          const traitsPreview = (member.personality_traits || []).slice(0, 2).join(', ');
          pos.textContent = (member.position_id || 'Staff') + (traitsPreview ? ` · ${traitsPreview}` : '');
          txt.appendChild(nm);
          txt.appendChild(pos);
          info.appendChild(txt);
          card.appendChild(info);

          const talkBtn = document.createElement('button');
          talkBtn.type = 'button';
          talkBtn.className = 'chip active';
          talkBtn.textContent = 'Talk';
          card.appendChild(talkBtn);

          card.addEventListener('click', () => {
            if (world3d) {
              world3d.focusWorker({ employee_id: member.id, display_name: member.display_name });
            }
            open3DWorkerHud(member.id);
          });
          staffWrap.appendChild(card);
        });
      }
      body.appendChild(staffWrap);

      // Footer actions: open full room inspector or remove room
      const foot = document.createElement('div');
      foot.className = 'row';
      foot.style.margin = '0.2rem 0 0';
      const inspBtn = document.createElement('button');
      inspBtn.type = 'button';
      inspBtn.className = 'chip';
      inspBtn.textContent = 'Full Room Inspector';
      inspBtn.addEventListener('click', () => {
        if (stageEl && stageEl.classList.contains('is-fullscreen')) exitFullscreenStage();
        onOpenRoom(r.id);
      });
      foot.appendChild(inspBtn);
      body.appendChild(foot);

      roomHudEl.appendChild(body);
    }

    async function open3DWorkerHud(employeeId) {
      if (global.FSHqAudio) global.FSHqAudio.playEffect('ui_click');
      if (!workerHudEl) {
        onOpenWorker(employeeId);
        return;
      }
      window.dispatchEvent(new Event('hq-hide-meeting'));
      state.hudMode = 'worker';
      state.hudWorkerId = employeeId;
      state.selectedWorkerId = employeeId;
      if (roomHudEl) roomHudEl.hidden = true;
      workerHudEl.hidden = false;
      syncStageHudClass();
      if (world3d) world3d.setSelectedWorker(employeeId);

      workerHudEl.innerHTML = '<div class="hq-3d-hud-head"><div><h3>Loading employee…</h3><div class="hq-3d-hud-sub">Opening direct channel</div></div><button type="button" class="chip" data-hud-close="1">×</button></div><div class="hq-3d-hud-body"><span class="muted">Fetching profile &amp; conversation history…</span></div>';
      const close0 = workerHudEl.querySelector('[data-hud-close]');
      if (close0) close0.addEventListener('click', () => close3DHuds(false));

      try {
        const [cardRes, interRes] = await Promise.all([
          fetch('/api/v1/workers/' + encodeURIComponent(employeeId) + '/card', { headers: getHeaders(), credentials: 'same-origin' }),
          fetch('/api/v1/employees/' + encodeURIComponent(employeeId) + '/interactions?limit=25', { headers: getHeaders(), credentials: 'same-origin' }),
        ]);
        const card = await cardRes.json();
        if (!cardRes.ok) throw new Error(card.detail || 'Employee not found');
        const interData = interRes.ok ? await interRes.json() : { interactions: [] };
        render3DWorkerHudContent(card, interData.interactions || []);
      } catch (err) {
        workerHudEl.innerHTML = `<div class="hq-3d-hud-head"><div><h3>Employee unavailable</h3></div><button type="button" class="chip" id="hq-worker-err-close">×</button></div><div class="hq-3d-hud-body">${err.message || err}</div>`;
        const b = document.getElementById('hq-worker-err-close');
        if (b) b.addEventListener('click', () => close3DHuds(false));
      }
    }

    function render3DWorkerHudContent(card, interactions) {
      if (!workerHudEl) return;
      workerHudEl.innerHTML = '';
      const idObj = card.identity || {};
      const employeeId = idObj.id;

      // Header
      const head = document.createElement('div');
      head.className = 'hq-3d-hud-head';
      const left = document.createElement('div');
      left.style.display = 'flex';
      left.style.alignItems = 'center';
      left.style.gap = '0.55rem';
      left.style.minWidth = '0';
      if (global.FSWorldSprites) {
        left.appendChild(global.FSWorldSprites.renderPortraitSvg({
          employee_id: employeeId,
          display_name: idObj.display_name,
          sprite: card.sprite || null,
        }, { size: 46, reducedMotion: isReduced() }));
      }
      const titleBox = document.createElement('div');
      titleBox.style.minWidth = '0';
      const h3 = document.createElement('h3');
      h3.textContent = idObj.display_name || employeeId;
      const sub = document.createElement('div');
      sub.className = 'hq-3d-hud-sub';
      sub.textContent = idObj.position_id || idObj.headline || 'Employee';
      titleBox.appendChild(h3);
      titleBox.appendChild(sub);
      left.appendChild(titleBox);
      head.appendChild(left);

      const hBtns = document.createElement('div');
      hBtns.className = 'row';
      hBtns.style.margin = '0';
      if (state.hudRoomId) {
        const backRm = document.createElement('button');
        backRm.type = 'button';
        backRm.className = 'chip';
        backRm.textContent = '← Room';
        backRm.addEventListener('click', () => open3DRoomHud(state.hudRoomId));
        hBtns.appendChild(backRm);
      }
      const closeBtn = document.createElement('button');
      closeBtn.type = 'button';
      closeBtn.className = 'chip';
      closeBtn.textContent = '×';
      closeBtn.setAttribute('aria-label', 'Close employee HUD');
      closeBtn.addEventListener('click', () => close3DHuds(false));
      hBtns.appendChild(closeBtn);
      head.appendChild(hBtns);
      workerHudEl.appendChild(head);

      // Scrollable body
      const body = document.createElement('div');
      body.className = 'hq-3d-hud-body';

      // Model badge + traits + skills
      const traitsWrap = document.createElement('div');
      traitsWrap.className = 'hq-trait-row';
      if (global.FSHqAudio) {
        const vp = global.FSHqAudio.getVoiceProfile(
          { employee_id: employeeId, display_name: idObj.display_name, department_id: card.department_id },
          idObj.display_name
        );
        const voiceBar = document.createElement('div');
        voiceBar.className = 'hq-worker-voice-bar';
        const vLbl = document.createElement('span');
        vLbl.textContent = `🎙 ${vp.voiceName}`;
        voiceBar.appendChild(vLbl);
        const sysVoices = global.FSHqAudio.getAvailableVoices();
        if (sysVoices.length > 1) {
          const vSel = document.createElement('select');
          vSel.setAttribute('aria-label', 'Select employee voice');
          const autoO = document.createElement('option');
          autoO.value = '';
          autoO.textContent = `Auto (${vp.voiceName})`;
          vSel.appendChild(autoO);
          sysVoices.forEach((sv) => {
            const o = document.createElement('option');
            o.value = sv.voiceURI;
            o.textContent = `${sv.name} (${sv.lang})`;
            if (vp.customized && vp.voiceURI === sv.voiceURI) o.selected = true;
            vSel.appendChild(o);
          });
          vSel.addEventListener('change', () => {
            global.FSHqAudio.setCustomVoice(employeeId, vSel.value);
            const nextVp = global.FSHqAudio.getVoiceProfile(employeeId, idObj.display_name);
            vLbl.textContent = `🎙 ${nextVp.voiceName}`;
          });
          voiceBar.appendChild(vSel);
        }
        const vTest = document.createElement('button');
        vTest.type = 'button';
        vTest.className = 'chip';
        vTest.style.padding = '0.14rem 0.45rem';
        vTest.style.fontSize = '0.7rem';
        vTest.textContent = '▶ Test Voice';
        vTest.addEventListener('click', () => {
          if (global.FSHqAudio.getState().muted) global.FSHqAudio.setMuted(false);
          global.FSHqAudio.speakEmployee({
            employeeId,
            name: idObj.display_name || employeeId,
            departmentId: card.department_id,
            text: `Hi, I'm ${idObj.display_name || employeeId}. How can I help right now?`,
            force: true,
            interrupt: true,
          });
        });
        voiceBar.appendChild(vTest);
        body.appendChild(voiceBar);
      }
      if (card.assigned_model) {
        const mp = document.createElement('span');
        mp.className = 'hq-trait-pill';
        mp.style.borderColor = 'rgba(167,139,250,0.55)';
        mp.textContent = 'AI: ' + (card.assigned_model.profile_id || card.assigned_model.model || 'active');
        traitsWrap.appendChild(mp);
      }
      (card.personality_traits || []).forEach((t) => {
        const p = document.createElement('span');
        p.className = 'hq-trait-pill';
        p.textContent = t;
        traitsWrap.appendChild(p);
      });
      const skillNames = Array.from(new Set([
        ...(card.custom_skills || []),
        ...((card.skills || []).map((s) => s.name || s)),
      ])).filter(Boolean);
      skillNames.slice(0, 8).forEach((s) => {
        const p = document.createElement('span');
        p.className = 'hq-trait-pill is-skill';
        p.textContent = s;
        traitsWrap.appendChild(p);
      });
      if (traitsWrap.childNodes.length) body.appendChild(traitsWrap);

      if (card.work_style || idObj.headline) {
        const bio = document.createElement('div');
        bio.className = 'muted';
        bio.style.fontSize = '0.76rem';
        bio.textContent = [idObj.headline, card.work_style, card.communication_style ? `Style: ${card.communication_style}` : ''].filter(Boolean).join(' · ');
        body.appendChild(bio);
      }

      // Quick actions: Sprite Studio + Inline Edit Profile
      const quickBar = document.createElement('div');
      quickBar.className = 'row';
      quickBar.style.margin = '0';
      const spriteBtn = document.createElement('button');
      spriteBtn.type = 'button';
      spriteBtn.className = 'chip';
      spriteBtn.textContent = 'Sprite Studio';
      spriteBtn.addEventListener('click', () => {
        if (stageEl && stageEl.classList.contains('is-fullscreen')) exitFullscreenStage();
        onOpenWorker(employeeId);
      });
      quickBar.appendChild(spriteBtn);

      const editToggle = document.createElement('button');
      editToggle.type = 'button';
      editToggle.className = 'chip';
      editToggle.textContent = 'Edit Traits & Skills';
      editToggle.disabled = !state.orgWriteEnabled;
      quickBar.appendChild(editToggle);
      body.appendChild(quickBar);

      // Collapsible Inline Profile Editor
      const editBox = document.createElement('form');
      editBox.hidden = true;
      editBox.className = 'hq-hud-task-card';
      editBox.innerHTML = `
        <label style="font-size:0.72rem">Display name<input id="hq-edit-emp-name" value=""/></label>
        <label style="font-size:0.72rem">Personality traits (comma-separated)<input id="hq-edit-emp-traits" value=""/></label>
        <label style="font-size:0.72rem">Skills (comma-separated)<input id="hq-edit-emp-skills" value=""/></label>
        <label style="font-size:0.72rem">Work style<input id="hq-edit-emp-style" value=""/></label>
        <div class="row" style="margin:0.3rem 0 0"><button type="submit" class="chip active">Save profile</button><span id="hq-edit-emp-status" class="muted" style="font-size:0.74rem"></span></div>
      `;
      editBox.querySelector('#hq-edit-emp-name').value = idObj.display_name || '';
      editBox.querySelector('#hq-edit-emp-traits').value = (card.personality_traits || []).join(', ');
      editBox.querySelector('#hq-edit-emp-skills').value = skillNames.join(', ');
      editBox.querySelector('#hq-edit-emp-style').value = card.work_style || '';
      editToggle.addEventListener('click', () => { editBox.hidden = !editBox.hidden; });
      editBox.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const stEl = editBox.querySelector('#hq-edit-emp-status');
        stEl.textContent = 'Saving…';
        try {
          const splitCsv = (s) => s.split(',').map((v) => v.trim()).filter(Boolean);
          const res = await fetch('/api/v1/workers/' + encodeURIComponent(employeeId) + '/profile', {
            method: 'PATCH',
            headers: Object.assign({
              'Content-Type': 'application/json',
              'Idempotency-Key': 'hud-prof-' + employeeId + '-' + Date.now(),
            }, getHeaders()),
            credentials: 'same-origin',
            body: JSON.stringify({
              payload: {
                display_name: editBox.querySelector('#hq-edit-emp-name').value.trim(),
                personality_traits: splitCsv(editBox.querySelector('#hq-edit-emp-traits').value),
                skills: splitCsv(editBox.querySelector('#hq-edit-emp-skills').value),
                work_style: editBox.querySelector('#hq-edit-emp-style').value.trim(),
              },
            }),
          });
          if (!res.ok) throw new Error(await res.text());
          stEl.textContent = 'Saved.';
          await onReloadAll();
          await open3DWorkerHud(employeeId);
        } catch (e) {
          stEl.textContent = e.message || String(e);
        }
      });
      body.appendChild(editBox);

      // Direct Conversation Log
      const chatTitle = document.createElement('div');
      chatTitle.className = 'hq-3d-hud-section-title';
      chatTitle.textContent = 'Direct Channel (Live AI Employee Interaction)';
      body.appendChild(chatTitle);

      const chatLog = document.createElement('div');
      chatLog.className = 'hq-chat-log';
      chatLog.id = 'hq-worker-chat-log';
      function appendInteraction(item) {
        const uMsg = document.createElement('div');
        uMsg.className = 'hq-chat-msg is-ceo';
        uMsg.textContent = item.prompt;
        chatLog.appendChild(uMsg);

        const eMsg = document.createElement('div');
        eMsg.className = 'hq-chat-msg is-emp';
        const txt = document.createElement('div');
        txt.textContent = item.response || item.reply || '';
        eMsg.appendChild(txt);
        const meta = document.createElement('div');
        meta.className = 'hq-chat-meta';
        meta.style.display = 'flex';
        meta.style.alignItems = 'center';
        meta.style.gap = '0.4rem';
        const tsStr = item.created_at || item.at || '';
        const metaTxt = document.createElement('span');
        metaTxt.textContent = `${item.profile_id || item.model_profile_id || 'model'} · ${item.usage_tokens || item.tokens_used || 0} tok · ${tsStr ? String(tsStr).slice(11, 19) : 'just now'}`;
        meta.appendChild(metaTxt);
        if (global.FSHqAudio && (item.response || item.reply)) {
          const spkBtn = document.createElement('button');
          spkBtn.type = 'button';
          spkBtn.className = 'meet-turn-speak-btn';
          spkBtn.textContent = '🔊';
          spkBtn.title = `Listen to ${idObj.display_name || employeeId}`;
          spkBtn.addEventListener('click', () => {
            if (global.FSHqAudio.getState().muted) global.FSHqAudio.setMuted(false);
            global.FSHqAudio.speakEmployee({
              employeeId,
              name: idObj.display_name || employeeId,
              departmentId: card.department_id,
              text: item.response || item.reply,
              force: true,
              interrupt: true,
            });
          });
          meta.appendChild(spkBtn);
        }
        eMsg.appendChild(meta);
        chatLog.appendChild(eMsg);
      }
      if (!interactions.length) {
        const empty = document.createElement('div');
        empty.className = 'muted';
        empty.style.fontSize = '0.76rem';
        empty.textContent = `Ask ${idObj.display_name || employeeId} for a status update, brainstorm, or give work guidance directly.`;
        chatLog.appendChild(empty);
      } else {
        interactions.forEach(appendInteraction);
      }
      body.appendChild(chatLog);
      workerHudEl.appendChild(body);
      requestAnimationFrame(() => { chatLog.scrollTop = chatLog.scrollHeight; });

      // Composer Footer
      const form = document.createElement('form');
      form.className = 'hq-chat-form';
      form.id = 'hq-worker-chat-form';

      const quickPrompts = document.createElement('div');
      quickPrompts.className = 'hq-trait-row';
      ['Status update?', 'Current blockers?', 'Propose next step'].forEach((qText) => {
        const qBtn = document.createElement('button');
        qBtn.type = 'button';
        qBtn.className = 'chip';
        qBtn.style.padding = '0.16rem 0.48rem';
        qBtn.style.fontSize = '0.7rem';
        qBtn.textContent = qText;
        qBtn.disabled = !state.orgWriteEnabled;
        qBtn.addEventListener('click', () => {
          const inp = document.getElementById('hq-worker-chat-input');
          if (inp) { inp.value = qText; inp.focus(); }
        });
        quickPrompts.appendChild(qBtn);
      });
      form.appendChild(quickPrompts);

      const inputRow = document.createElement('div');
      inputRow.className = 'hq-chat-input-row';
      const inp = document.createElement('input');
      inp.id = 'hq-worker-chat-input';
      inp.type = 'text';
      inp.placeholder = state.orgWriteEnabled
        ? `Message ${idObj.display_name || employeeId}…`
        : 'Read-only mode (organization.write required)';
      inp.disabled = !state.orgWriteEnabled;
      inp.required = true;
      const sendBtn = document.createElement('button');
      sendBtn.type = 'submit';
      sendBtn.className = 'chip active';
      sendBtn.id = 'hq-worker-chat-send';
      sendBtn.textContent = 'Send';
      sendBtn.disabled = !state.orgWriteEnabled;
      inputRow.appendChild(inp);
      inputRow.appendChild(sendBtn);
      form.appendChild(inputRow);

      const statusLine = document.createElement('div');
      statusLine.id = 'hq-worker-chat-status';
      statusLine.className = 'muted';
      statusLine.style.fontSize = '0.73rem';
      form.appendChild(statusLine);

      form.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const msg = inp.value.trim();
        if (!msg || !state.orgWriteEnabled) return;
        sendBtn.disabled = true;
        inp.disabled = true;
        statusLine.textContent = 'Thinking via assigned AI model…';
        try {
          const res = await fetch('/api/v1/employees/' + encodeURIComponent(employeeId) + '/interact', {
            method: 'POST',
            headers: Object.assign({
              'Content-Type': 'application/json',
              'Idempotency-Key': 'hud-chat-' + employeeId + '-' + Date.now(),
            }, getHeaders()),
            credentials: 'same-origin',
            body: JSON.stringify({
              payload: {
                message: msg,
                room_id: state.hudRoomId || state.selectedRoomId || undefined,
              },
            }),
          });
          const bodyJson = await res.json().catch(() => ({}));
          if (!res.ok) {
            throw new Error(bodyJson.detail || ('Request failed (' + res.status + ')'));
          }
          const result = bodyJson.result || bodyJson;
          const replyText = result.reply || result.response || '';
          const profId = result.profile_id || result.model_profile_id || 'AI';
          const tokUsed = result.usage_tokens || result.tokens_used || 0;
          if (chatLog.querySelector('.muted')) chatLog.innerHTML = '';
          appendInteraction({
            prompt: msg,
            response: replyText,
            profile_id: profId,
            usage_tokens: tokUsed,
            created_at: new Date().toISOString(),
          });
          chatLog.scrollTop = chatLog.scrollHeight;
          inp.value = '';
          statusLine.textContent = `Replied via ${profId} (${tokUsed} tok).`;
          if (world3d && world3d.setWorkerBubble) {
            world3d.setWorkerBubble(employeeId, replyText, 16000);
          }
          if (global.FSHqAudio && replyText) {
            global.FSHqAudio.speakEmployee({
              employeeId,
              name: idObj.display_name || employeeId,
              departmentId: card.department_id,
              text: replyText,
              turnKey: 'hud-reply-' + employeeId + '-' + Date.now(),
              interrupt: true,
            });
          }
          pushLiveEvent({ kind: 'employee.interaction', room_id: state.hudRoomId, at: new Date().toISOString() });
        } catch (err) {
          statusLine.textContent = err.message || String(err);
        } finally {
          sendBtn.disabled = !state.orgWriteEnabled;
          inp.disabled = !state.orgWriteEnabled;
          if (state.orgWriteEnabled) inp.focus();
        }
      });

      workerHudEl.appendChild(form);
    }

    function setStageSize(size) {
      if (!stageEl) return;
      state.stageSize = size || 'standard';
      stageEl.style.height = '';
      stageEl.classList.remove('size-compact', 'size-standard', 'size-theater');
      if (state.stageSize === 'compact') stageEl.classList.add('size-compact');
      else if (state.stageSize === 'theater') stageEl.classList.add('size-theater');
      else stageEl.classList.add('size-standard');
      document.querySelectorAll('[data-hq-size]').forEach((btn) => {
        btn.classList.toggle('active', btn.getAttribute('data-hq-size') === state.stageSize);
      });
      if (world3d && state.mode === '3d') {
        requestAnimationFrame(() => world3d.resize());
        setTimeout(() => world3d.resize(), 120);
      }
    }

    function enterFullscreenStage() {
      if (!stageEl) return;
      stageEl.classList.add('is-fullscreen', 'is-expanded');
      if (stageEl.requestFullscreen) {
        stageEl.requestFullscreen().catch(() => {});
      }
      const fsBtn = document.getElementById('hq-fullscreen-btn');
      const expBtn = document.getElementById('hq-expand-btn');
      if (fsBtn) { fsBtn.textContent = 'Exit Full Screen'; fsBtn.classList.add('active'); }
      if (expBtn) expBtn.textContent = 'Exit Full Screen';
      if (world3d && state.mode === '3d') {
        requestAnimationFrame(() => world3d.resize());
        setTimeout(() => world3d.resize(), 150);
      }
    }

    function exitFullscreenStage() {
      if (!stageEl) return;
      stageEl.classList.remove('is-fullscreen', 'is-expanded');
      if (document.fullscreenElement === stageEl && document.exitFullscreen) {
        document.exitFullscreen().catch(() => {});
      }
      const fsBtn = document.getElementById('hq-fullscreen-btn');
      const expBtn = document.getElementById('hq-expand-btn');
      if (fsBtn) { fsBtn.textContent = 'Full Screen'; fsBtn.classList.remove('active'); }
      if (expBtn) expBtn.textContent = 'Expand';
      if (world3d && state.mode === '3d') {
        requestAnimationFrame(() => world3d.resize());
        setTimeout(() => world3d.resize(), 150);
      }
    }

    function toggleFullscreenStage() {
      if (!stageEl) return;
      if (stageEl.classList.contains('is-fullscreen') || document.fullscreenElement === stageEl) {
        exitFullscreenStage();
      } else {
        enterFullscreenStage();
      }
    }

    function zoomToRoomById(roomId) {
      const rooms = (state.data && state.data.rooms) || [];
      const room = rooms.find((r) => r.id === roomId);
      if (!room) return;
      state.selectedRoomId = room.id;
      if (world3d && state.mode === '3d') {
        world3d.zoomIntoRoom(room);
        if (!appTakes('zoomed', room.id)) open3DRoomHud(room.id);
      } else if (!appTakes('zoomed', room.id)) {
        onOpenRoom(room.id);
      }
    }

    function syncInspectorGrid() {
      const grid = document.querySelector('.desk-grid');
      if (!grid) return;
      const roomPanel = document.getElementById('room-detail');
      const workerPanel = document.getElementById('worker-card');
      const hasOpen = (roomPanel && !roomPanel.hidden) || (workerPanel && !workerPanel.hidden);
      grid.classList.toggle('has-inspector', !!hasOpen);
      if (world3d && state.mode === '3d') {
        requestAnimationFrame(() => world3d.resize());
      }
    }

    function isReduced() {
      return state.reducedMotion || (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    }

    function applyReducedMotionClass() {
      if (stageEl) stageEl.classList.toggle('hq-reduced-motion', isReduced());
    }

    function activePlan() {
      if (!state.data || !(state.data.floorplans || []).length) return null;
      const list = state.data.floorplans;
      const found = list.find((p) => p.id === state.selectedFloorplanId);
      if (found) return found;
      const preferred = list.find((p) => p.id === state.data.active_floorplan_id);
      const chosen = preferred || list[list.length - 1];
      state.selectedFloorplanId = chosen.id;
      return chosen;
    }

    function activeFloorRooms() {
      const plan = activePlan();
      if (!plan) return [];
      return (state.data.rooms || []).filter((r) => r.floorplan_id === plan.id);
    }

    function unmetMap() {
      const map = new Map();
      ((state.data && state.data.unmet_requirements) || []).forEach((gap) => {
        if (!map.has(gap.department_id)) map.set(gap.department_id, []);
        map.get(gap.department_id).push(gap);
      });
      return map;
    }

    function sessionsByRoomAndWorker() {
      const byRoom = new Map();
      const byWorker = new Map();
      const allRooms = (state.data && state.data.rooms) || [];
      (state.activity || []).forEach((item) => {
        const fallback = allRooms.find((r) => r.department_id && r.department_id === item.department_id);
        const rid = item.room_id || (fallback && fallback.id);
        if (rid) {
          if (!byRoom.has(rid)) byRoom.set(rid, []);
          byRoom.get(rid).push(item);
        }
        (item.participants || []).forEach((pid) => {
          if (!byWorker.has(pid)) byWorker.set(pid, item.kind);
        });
      });
      return { byRoom, byWorker };
    }

    function showTooltip(event, title, lines) {
      if (!tooltipEl || !stageEl) return;
      tooltipEl.innerHTML = '';
      const strong = document.createElement('strong');
      strong.textContent = title;
      tooltipEl.appendChild(strong);
      (lines || []).forEach((line) => {
        const div = document.createElement('div');
        div.textContent = line;
        tooltipEl.appendChild(div);
      });
      tooltipEl.hidden = false;
      positionTooltip(event);
    }

    function positionTooltip(event) {
      if (!tooltipEl || tooltipEl.hidden || !stageEl || !event) return;
      const rect = stageEl.getBoundingClientRect();
      let left = event.clientX - rect.left + 14;
      let top = event.clientY - rect.top + 14;
      const maxL = rect.width - tooltipEl.offsetWidth - 10;
      const maxT = rect.height - tooltipEl.offsetHeight - 36;
      if (left > maxL) left = Math.max(8, event.clientX - rect.left - tooltipEl.offsetWidth - 12);
      if (top > maxT) top = Math.max(8, event.clientY - rect.top - tooltipEl.offsetHeight - 12);
      tooltipEl.style.left = left + 'px';
      tooltipEl.style.top = top + 'px';
    }

    function hideTooltip() {
      if (tooltipEl) tooltipEl.hidden = true;
    }

    function isoPoint(gx, gy, originX, originY) {
      return {
        x: originX + (gx - gy) * ISO_TILE_W,
        y: originY + (gx + gy) * ISO_TILE_H,
      };
    }

    function applyCameraTransform(mode) {
      const svg = mode === 'iso' ? isoSvg : floorSvg;
      if (!svg) return;
      const vp = svg.querySelector('.hq-camera-root');
      if (!vp) return;
      const cam = state.camera[mode];
      vp.setAttribute('transform', `translate(${cam.x.toFixed(1)}, ${cam.y.toFixed(1)}) scale(${cam.scale.toFixed(3)})`);
    }

    function fitCamera(mode) {
      const target = mode || state.mode;
      if (target === '3d' && world3d) {
        world3d.setPreset(state.preset3d || 'orbit');
        return;
      }
      if (target !== 'iso' && target !== 'plan') return;
      state.camera[target] = { x: 0, y: 0, scale: 1 };
      applyCameraTransform(target);
    }

    function zoomCamera(factor) {
      if (state.mode === '3d' && world3d) {
        world3d.zoomBy(1 / factor);
        return;
      }
      const m = state.mode === 'plan' ? 'plan' : 'iso';
      const cam = state.camera[m];
      const next = Math.max(0.55, Math.min(2.6, cam.scale * factor));
      cam.scale = next;
      applyCameraTransform(m);
    }

    function panCamera(dx, dy) {
      if (state.mode === '3d' && world3d) {
        world3d.rotateBy(dx * 0.008);
        return;
      }
      const m = state.mode === 'plan' ? 'plan' : 'iso';
      state.camera[m].x += dx;
      state.camera[m].y += dy;
      applyCameraTransform(m);
    }

    function syncFloorSelector() {
      if (!floorSelect) return;
      const plans = (state.data && state.data.floorplans) || [];
      floorSelect.innerHTML = '';
      if (!plans.length) {
        const opt = document.createElement('option');
        opt.value = '';
        opt.textContent = 'No floorplan (expansions)';
        floorSelect.appendChild(opt);
        floorSelect.disabled = true;
        return;
      }
      floorSelect.disabled = false;
      plans.forEach((plan) => {
        const opt = document.createElement('option');
        opt.value = plan.id;
        opt.textContent = plan.name + ' (' + (plan.rooms || []).length + ' rooms · ' + plan.grid_cols + '×' + plan.grid_rows + ')';
        if (plan.id === state.selectedFloorplanId) opt.selected = true;
        floorSelect.appendChild(opt);
      });
    }

    function updateTickerStats() {
      if (!tickerStatsEl || !state.data) return;
      const plan = activePlan();
      const rooms = plan ? activeFloorRooms() : (state.data.rooms || []);
      const staffCount = rooms.reduce((acc, r) => acc + ((r.workers || []).length), 0);
      const openAct = (state.activity || []).length;
      tickerStatsEl.textContent =
        rooms.length + ' rooms · ' + staffCount + ' staff · ' + openAct + ' active sessions · Occupancy ≠ running models';
    }

    function renderStarfieldDefs(svg, prefix) {
      const defs = el('defs', {}, svg);
      // Soft glow filter
      const filter = el('filter', { id: prefix + '-glow', x: '-30%', y: '-30%', width: '160%', height: '160%' }, defs);
      el('feGaussianBlur', { stdDeviation: '2.5', result: 'blur' }, filter);
      const merge = el('feMerge', {}, filter);
      el('feMergeNode', { in: 'blur' }, merge);
      el('feMergeNode', { in: 'SourceGraphic' }, merge);

      // Deck gradient
      const deckGrad = el('linearGradient', { id: prefix + '-deck', x1: '0%', y1: '0%', x2: '100%', y2: '100%' }, defs);
      el('stop', { offset: '0%', 'stop-color': '#0f1b33' }, deckGrad);
      el('stop', { offset: '100%', 'stop-color': '#09101f' }, deckGrad);
    }

    function drawCollabArcs(layer, mode) {
      if (!state.showActivity) return;
      const centers = state.roomCenters[mode];
      const reduced = isReduced();
      (state.activity || []).forEach((session) => {
        if (session.kind !== 'cross_department') return;
        const targetRoomId = session.room_id || state.roomByDept.get(session.department_id);
        const dest = targetRoomId && centers.get(targetRoomId);
        if (!dest) return;
        // Try to locate requester room from participants
        let src = null;
        (session.participants || []).forEach((p) => {
          if (src) return;
          const deptGuess = String(p).split(':')[0];
          const srcRoomId = state.roomByDept.get(deptGuess);
          if (srcRoomId && srcRoomId !== targetRoomId && centers.has(srcRoomId)) {
            src = centers.get(srcRoomId);
          }
        });
        if (!src) {
          // Fallback: executive boardroom if available
          const execRoomId = state.roomByDept.get('executive');
          if (execRoomId && execRoomId !== targetRoomId && centers.has(execRoomId)) {
            src = centers.get(execRoomId);
          }
        }
        if (!src) return;
        const mx = (src.x + dest.x) / 2;
        const my = Math.min(src.y, dest.y) - 44;
        el('path', {
          d: `M ${src.x.toFixed(1)} ${src.y.toFixed(1)} Q ${mx.toFixed(1)} ${my.toFixed(1)} ${dest.x.toFixed(1)} ${dest.y.toFixed(1)}`,
          fill: 'none',
          stroke: '#22d3ee',
          'stroke-width': '2',
          class: reduced ? '' : 'hq-collab-arc',
          opacity: '0.85',
        }, layer);
        el('circle', { cx: dest.x, cy: dest.y, r: 3.5, fill: '#22d3ee' }, layer);
      });
    }

    function handleEmptyCellClick(gx, gy) {
      if (!state.architectOpen || !state.orgWriteEnabled) return;
      const plan = activePlan();
      if (!plan) return;
      if (state.architectTool === 'move' && state.movingRoomId) {
        moveRoomTo(plan.id, state.movingRoomId, gx, gy);
        return;
      }
      if (state.architectTool === 'add') {
        const xInput = document.getElementById('hq-arch-x');
        const yInput = document.getElementById('hq-arch-y');
        if (xInput) xInput.value = String(gx);
        if (yInput) yInput.value = String(gy);
        if (architectStatus) {
          architectStatus.textContent = `Selected cell ${colLabel(gx)}${gy + 1} (${gx}, ${gy}). Click Place room to persist.`;
        }
      }
    }

    function handleRoomSelect(room) {
      state.selectedRoomId = room.id;
      if (state.architectOpen && state.architectTool === 'move') {
        state.movingRoomId = room.id;
        if (architectStatus) {
          architectStatus.textContent = `Moving "${room.label || room.id}". Click any open grid tile to relocate.`;
        }
        render();
        return;
      }
      render();
      if (appTakes('room', room.id)) return;
      if (state.mode === '3d' && roomHudEl) {
        open3DRoomHud(room.id);
      } else {
        onOpenRoom(room.id);
      }
    }

    function renderIsometric() {
      if (!isoSvg) return;
      isoSvg.innerHTML = '';
      state.roomCenters.iso.clear();
      state.roomByDept.clear();
      renderStarfieldDefs(isoSvg, 'iso');

      const plan = activePlan();
      const rooms = plan ? activeFloorRooms() : [];
      const expansions = (state.data && state.data.expansions) || [];
      const hasPlan = !!plan;
      const { byRoom, byWorker } = sessionsByRoomAndWorker();
      const gaps = unmetMap();
      const reduced = isReduced();
      const furnitureApi = global.FSWorldFurniture;
      const spriteApi = global.FSWorldSprites;

      if (!hasPlan && !expansions.length) {
        isoSvg.setAttribute('viewBox', '0 0 820 460');
        const camRoot = el('g', { class: 'hq-camera-root' }, isoSvg);
        // Clean honest empty campus deck
        const ox = 410;
        const oy = 115;
        for (let gy = 0; gy < 4; gy += 1) {
          for (let gx = 0; gx < 4; gx += 1) {
            const p0 = isoPoint(gx, gy, ox, oy);
            const p1 = isoPoint(gx + 1, gy, ox, oy);
            const p2 = isoPoint(gx + 1, gy + 1, ox, oy);
            const p3 = isoPoint(gx, gy + 1, ox, oy);
            el('polygon', {
              points: `${p0.x},${p0.y} ${p1.x},${p1.y} ${p2.x},${p2.y} ${p3.x},${p3.y}`,
              fill: 'rgba(15, 23, 42, 0.5)',
              stroke: 'rgba(120, 170, 255, 0.16)',
              'stroke-width': '1',
            }, camRoot);
          }
        }
        const msg = el('text', {
          x: 410, y: 390, 'text-anchor': 'middle',
          fill: '#9aa8c0', 'font-size': '13', 'font-family': 'Manrope, system-ui, sans-serif',
        }, camRoot);
        msg.textContent = 'No persisted rooms yet. Create a default floorplan or accept a project expansion.';
        applyCameraTransform('iso');
        return;
      }

      if (hasPlan) {
        const cols = plan.grid_cols;
        const rows = plan.grid_rows;
        const totalW = (cols + rows) * ISO_TILE_W + 180;
        const totalH = (cols + rows) * ISO_TILE_H + 170;
        const originX = rows * ISO_TILE_W + 90;
        const originY = 78;
        isoSvg.setAttribute('viewBox', `0 0 ${totalW} ${totalH}`);
        const camRoot = el('g', { class: 'hq-camera-root' }, isoSvg);

        // Campus structural baseplate slab
        const c0 = isoPoint(0, 0, originX, originY);
        const c1 = isoPoint(cols, 0, originX, originY);
        const c2 = isoPoint(cols, rows, originX, originY);
        const c3 = isoPoint(0, rows, originX, originY);
        const slabDepth = 16;
        el('polygon', {
          points: `${c3.x},${c3.y} ${c2.x},${c2.y} ${c2.x},${c2.y + slabDepth} ${c3.x},${c3.y + slabDepth}`,
          fill: '#0a1224', stroke: 'rgba(120,170,255,0.22)', 'stroke-width': '1',
        }, camRoot);
        el('polygon', {
          points: `${c1.x},${c1.y} ${c2.x},${c2.y} ${c2.x},${c2.y + slabDepth} ${c1.x},${c1.y + slabDepth}`,
          fill: '#070d1b', stroke: 'rgba(120,170,255,0.22)', 'stroke-width': '1',
        }, camRoot);
        el('polygon', {
          points: `${c0.x},${c0.y} ${c1.x},${c1.y} ${c2.x},${c2.y} ${c3.x},${c3.y}`,
          fill: 'url(#iso-deck)', stroke: 'rgba(120,170,255,0.34)', 'stroke-width': '1.2',
        }, camRoot);

        // Occupied map for empty cells
        const occupied = new Set();
        rooms.forEach((r) => {
          if (r.department_id) state.roomByDept.set(r.department_id, r.id);
          for (let x = r.grid_x; x < r.grid_x + r.width; x += 1) {
            for (let y = r.grid_y; y < r.grid_y + r.height; y += 1) {
              occupied.add(`${x},${y}`);
            }
          }
        });

        // Draw grid tiles + coordinate markers
        const gridLayer = el('g', { class: 'hq-iso-grid' }, camRoot);
        for (let gy = 0; gy < rows; gy += 1) {
          for (let gx = 0; gx < cols; gx += 1) {
            const p0 = isoPoint(gx, gy, originX, originY);
            const p1 = isoPoint(gx + 1, gy, originX, originY);
            const p2 = isoPoint(gx + 1, gy + 1, originX, originY);
            const p3 = isoPoint(gx, gy + 1, originX, originY);
            const isEmpty = !occupied.has(`${gx},${gy}`);
            const tile = el('polygon', {
              points: `${p0.x},${p0.y} ${p1.x},${p1.y} ${p2.x},${p2.y} ${p3.x},${p3.y}`,
              fill: isEmpty && state.architectOpen && state.architectTool !== 'inspect'
                ? 'rgba(59, 130, 246, 0.08)'
                : 'transparent',
              stroke: state.showGrid ? 'rgba(120, 170, 255, 0.14)' : 'none',
              'stroke-width': '0.9',
              class: isEmpty && state.architectOpen ? 'hq-grid-cell-empty' : '',
            }, gridLayer);
            if (isEmpty && state.architectOpen) {
              tile.setAttribute('data-grid-x', gx);
              tile.setAttribute('data-grid-y', gy);
              enableActivation(tile, () => handleEmptyCellClick(gx, gy), `Empty cell ${colLabel(gx)}${gy + 1}`);
            }
          }
        }
        if (state.showGrid) {
          for (let gx = 0; gx < cols; gx += 1) {
            const p = isoPoint(gx + 0.5, 0, originX, originY);
            const t = el('text', {
              x: p.x, y: p.y - 6, 'text-anchor': 'middle',
              fill: 'rgba(154,168,192,0.55)', 'font-size': '9', 'font-family': 'Manrope, sans-serif',
            }, gridLayer);
            t.textContent = colLabel(gx);
          }
          for (let gy = 0; gy < rows; gy += 1) {
            const p = isoPoint(0, gy + 0.5, originX, originY);
            const t = el('text', {
              x: p.x - 10, y: p.y + 2, 'text-anchor': 'end',
              fill: 'rgba(154,168,192,0.55)', 'font-size': '9', 'font-family': 'Manrope, sans-serif',
            }, gridLayer);
            t.textContent = String(gy + 1);
          }
        }

        // Depth-sorted multi-cell rooms
        const sortedRooms = [...rooms].sort((a, b) => {
          const da = (a.grid_x + a.width) + (a.grid_y + a.height);
          const db = (b.grid_x + b.width) + (b.grid_y + b.height);
          return da !== db ? da - db : (a.grid_y - b.grid_y || a.grid_x - b.grid_x);
        });

        const roomsLayer = el('g', { class: 'hq-iso-rooms' }, camRoot);
        const isoLabels = [];
        sortedRooms.forEach((room) => {
          const kind = furnitureApi ? furnitureApi.furnitureKind(room.room_type) : 'desk';
          const theme = furnitureApi ? furnitureApi.themeFor(room.room_type) : {
            floorA: '#1c2f4f', wallLeft: '#253c63', wallRight: '#1b2d4d', trim: '#93c5fd', accent: '#3b82f6',
          };
          const planned = room.status === 'planned';
          const dormant = room.department_initially_active === 0 || room.department_status === 'dormant' || room.status === 'inactive';
          const wallH = planned ? ISO_WALL_PLANNED : ISO_WALL_ACTIVE;
          const frontH = planned ? 6 : 8;

          const pTop = isoPoint(room.grid_x, room.grid_y, originX, originY);
          const pRight = isoPoint(room.grid_x + room.width, room.grid_y, originX, originY);
          const pBottom = isoPoint(room.grid_x + room.width, room.grid_y + room.height, originX, originY);
          const pLeft = isoPoint(room.grid_x, room.grid_y + room.height, originX, originY);

          const cx = (pTop.x + pBottom.x) / 2;
          const cy = (pTop.y + pBottom.y) / 2;
          state.roomCenters.iso.set(room.id, { x: cx, y: cy - 8 });

          const g = el('g', {
            class: 'hq-room-group'
              + (state.selectedRoomId === room.id ? ' is-selected' : '')
              + (dormant ? ' is-dormant' : '')
              + (!reduced && !planned ? ' iso-rise' : ''),
            'data-room-id': room.id,
          }, roomsLayer);

          const roomSessions = byRoom.get(room.id) || [];
          const workers = room.workers || [];
          const deptGaps = room.department_id ? (gaps.get(room.department_id) || []) : [];

          enableActivation(g, () => handleRoomSelect(room), (room.label || room.room_type) + ' room');
          g.addEventListener('mouseenter', (ev) => {
            const seatInfo = room.seat
              ? `Head: ${room.seat.status}${room.seat.principal_id ? ' (' + room.seat.principal_id + ')' : ''}`
              : 'Head seat: unassigned';
            const lines = [
              `Type: ${room.room_type} · ${room.width}×${room.height} · cap ${room.capacity}`,
              seatInfo,
              `Staff: ${workers.length} · Open sessions: ${roomSessions.length}`,
            ];
            if (dormant) lines.push('Department dormant until activated');
            if (deptGaps.length) lines.push('Warning: unmet room requirement');
            showTooltip(ev, room.label || room.room_type, lines);
          });
          g.addEventListener('mousemove', positionTooltip);
          g.addEventListener('mouseleave', hideTooltip);

          // Floor polygon
          el('polygon', {
            points: `${pTop.x},${pTop.y} ${pRight.x},${pRight.y} ${pBottom.x},${pBottom.y} ${pLeft.x},${pLeft.y}`,
            fill: planned ? 'rgba(42, 32, 64, 0.72)' : theme.floorA,
            stroke: state.selectedRoomId === room.id ? '#ffffff' : (planned ? '#8b5cf6' : theme.trim),
            'stroke-width': state.selectedRoomId === room.id ? '1.8' : '1.1',
            'stroke-dasharray': planned ? '4 2' : null,
          }, g);

          // Subtle inner floor neon bevel
          const insetLerp = (pt) => `${(cx + (pt.x - cx) * 0.88).toFixed(1)},${(cy + (pt.y - cy) * 0.88).toFixed(1)}`;
          el('polygon', {
            points: [pTop, pRight, pBottom, pLeft].map(insetLerp).join(' '),
            fill: 'none',
            stroke: theme.trim,
            'stroke-width': '0.5',
            opacity: '0.28',
          }, g);

          // Back-left wall (pLeft -> pTop)
          el('polygon', {
            points: `${pLeft.x},${pLeft.y} ${pTop.x},${pTop.y} ${pTop.x},${pTop.y - wallH} ${pLeft.x},${pLeft.y - wallH}`,
            fill: planned ? 'rgba(59, 29, 117, 0.55)' : theme.wallLeft,
            stroke: planned ? '#a78bfa' : theme.trim,
            'stroke-width': '0.8',
          }, g);

          // Back-right wall (pTop -> pRight)
          el('polygon', {
            points: `${pTop.x},${pTop.y} ${pRight.x},${pRight.y} ${pRight.x},${pRight.y - wallH} ${pTop.x},${pTop.y - wallH}`,
            fill: planned ? 'rgba(46, 21, 92, 0.55)' : theme.wallRight,
            stroke: planned ? '#a78bfa' : theme.trim,
            'stroke-width': '0.8',
          }, g);

          // Glowing top architectural wall trim strip
          el('polyline', {
            points: `${pLeft.x},${pLeft.y - wallH} ${pTop.x},${pTop.y - wallH} ${pRight.x},${pRight.y - wallH}`,
            fill: 'none',
            stroke: state.movingRoomId === room.id ? '#f5b942' : theme.trim,
            'stroke-width': '1.6',
            opacity: '0.85',
          }, g);

          // Architectural interior furniture
          if (state.showFurniture && !planned && furnitureApi) {
            const furniture = el('g', {
              class: 'iso-furniture',
              'data-furniture': kind,
              'data-room-id': room.id,
            }, g);
            const fScale = Math.min(1.35, 0.82 + Math.min(room.width, room.height) * 0.16);
            furnitureApi.drawIsoFurniture(furniture, kind, cx, cy - 2, fScale);
          }

          // Persisted workers rendered as layered SVG character sprites
          if (state.showWorkers && spriteApi && workers.length) {
            const visible = workers.slice(0, 6);
            const span = Math.min(34, (room.width + room.height) * 12);
            visible.forEach((worker, idx) => {
              const angle = (idx / Math.max(1, visible.length)) * Math.PI * 1.4 - Math.PI * 0.2;
              const wx = visible.length === 1 ? cx + 10 : cx + Math.cos(angle) * (span * 0.65);
              const wy = visible.length === 1 ? cy + 2 : cy + Math.sin(angle) * (span * 0.34) + 2;
              const actKind = byWorker.get(worker.employee_id) || (roomSessions[0] && roomSessions[0].kind) || null;
              const spriteGroup = spriteApi.createSpriteGroup(worker, {
                x: wx,
                y: wy,
                scale: 0.62,
                activityKind: state.showActivity ? actKind : null,
                reducedMotion: reduced,
                showNameplate: visible.length <= 2,
              });
              spriteGroup.setAttribute('data-worker-id', worker.employee_id);
              enableActivation(spriteGroup, (event) => {
                if (event && event.stopPropagation) event.stopPropagation();
                state.selectedWorkerId = worker.employee_id;
                if (appTakes('person', worker.employee_id)) return;
                onOpenWorker(worker.employee_id);
              }, (worker.display_name || worker.employee_id) + ' (' + worker.position_id + ')');
              spriteGroup.addEventListener('mouseenter', (ev) => {
                ev.stopPropagation();
                showTooltip(ev, worker.display_name || worker.employee_id, [
                  worker.position_id,
                  worker.sprite ? `Sprite: ${worker.sprite.sprite_set} (${worker.sprite.palette || 'default'})` : 'Sprite: neutral placeholder',
                  actKind ? `Active session: ${actKind}` : 'No open session',
                ]);
              });
              spriteGroup.addEventListener('mouseleave', hideTooltip);
              g.appendChild(spriteGroup);
            });
            if (workers.length > visible.length) {
              const more = el('text', {
                x: pRight.x - 12, y: pRight.y + 4,
                fill: '#e8eef8', 'font-size': '8', 'font-weight': '700',
              }, g);
              more.textContent = '+' + (workers.length - visible.length);
            }
          }

          // Translucent front cutaway glass walls so interior stays crisp
          el('polygon', {
            points: `${pLeft.x},${pLeft.y} ${pBottom.x},${pBottom.y} ${pBottom.x},${pBottom.y - frontH} ${pLeft.x},${pLeft.y - frontH}`,
            fill: 'rgba(147, 197, 253, 0.14)',
            stroke: theme.trim,
            'stroke-width': '0.6',
            'pointer-events': 'none',
          }, g);
          el('polygon', {
            points: `${pBottom.x},${pBottom.y} ${pRight.x},${pRight.y} ${pRight.x},${pRight.y - frontH} ${pBottom.x},${pBottom.y - frontH}`,
            fill: 'rgba(147, 197, 253, 0.1)',
            stroke: theme.trim,
            'stroke-width': '0.6',
            'pointer-events': 'none',
          }, g);

          // Queue room nameplate badge for collision-free top-layer placement
          const title = String(room.label || room.room_type || room.id);
          const shortTitle = title.length > 14 ? title.slice(0, 13) + '…' : title;
          isoLabels.push({
            room,
            x: cx,
            y: pBottom.y - 6,
            text: shortTitle,
            stroke: roomSessions.length ? '#f5b942' : theme.trim,
            active: roomSessions.length > 0,
            selected: state.selectedRoomId === room.id,
            priority: (state.selectedRoomId === room.id ? 500 : 0) + (roomSessions.length ? 100 : 0) + workers.length * 10,
          });

          // Honest dormant / planned pill
          if (planned || dormant) {
            el('rect', {
              x: pTop.x - 21, y: pTop.y - wallH - 12, width: 42, height: 10, rx: 5,
              fill: planned ? 'rgba(139,92,246,0.85)' : 'rgba(51,65,85,0.9)',
              'pointer-events': 'none',
            }, g);
            const dt = el('text', {
              x: pTop.x, y: pTop.y - wallH - 4.8, 'text-anchor': 'middle',
              fill: '#ffffff', 'font-size': '6', 'font-weight': '700',
              'pointer-events': 'none',
            }, g);
            dt.textContent = planned ? 'PLANNED' : 'DORMANT';
          }

          // Unmet requirement amber warning badge
          if (deptGaps.length) {
            el('polygon', {
              points: `${pLeft.x + 8},${pLeft.y - wallH - 9} ${pLeft.x + 14},${pLeft.y - wallH + 1} ${pLeft.x + 2},${pLeft.y - wallH + 1}`,
              fill: '#f5b942', stroke: '#070b14', 'stroke-width': '0.8',
              'pointer-events': 'none',
            }, g);
          }

          // Live activity badge on room top corner
          if (state.showActivity && roomSessions.length) {
            const firstKind = roomSessions[0].kind;
            const actCol = (spriteApi && spriteApi.ACTIVITY_STYLES[firstKind] && spriteApi.ACTIVITY_STYLES[firstKind].color) || '#f5b942';
            el('circle', {
              cx: pRight.x - 8, cy: pRight.y - wallH + 3, r: 6.5,
              fill: actCol, stroke: '#070b14', 'stroke-width': '1.2',
              class: 'activity-badge' + (reduced ? '' : ' activity-pulse'),
              'aria-label': roomSessions.length + ' active session' + (roomSessions.length === 1 ? '' : 's'),
            }, g);
            const cnt = el('text', {
              x: pRight.x - 8, y: pRight.y - wallH + 5.5, 'text-anchor': 'middle',
              fill: '#070b14', 'font-size': '7.2', 'font-weight': '800',
              'pointer-events': 'none',
            }, g);
            cnt.textContent = String(roomSessions.length);
          }
        });

        // Cross-department collaboration arcs layer
        const arcsLayer = el('g', { class: 'hq-iso-arcs', 'pointer-events': 'none' }, camRoot);
        drawCollabArcs(arcsLayer, 'iso');

        // Collision-free top-layer isometric room nameplates
        const labelLayer = el('g', { class: 'hq-iso-labels', 'pointer-events': 'none' }, camRoot);
        const placedIso = [];
        isoLabels.sort((a, b) => b.priority - a.priority);
        isoLabels.forEach((item) => {
          const bw = Math.max(46, item.text.length * 4.7 + 12);
          const bh = 13;
          let chosenY = null;
          const offsets = [0, -14, 14, -26, 26];
          for (let i = 0; i < offsets.length; i += 1) {
            const ty = item.y + offsets[i];
            const box = { x0: item.x - bw / 2 - 2, y0: ty - bh / 2 - 2, x1: item.x + bw / 2 + 2, y1: ty + bh / 2 + 2 };
            const hit = placedIso.some((b) => !(box.x1 < b.x0 || box.x0 > b.x1 || box.y1 < b.y0 || box.y0 > b.y1));
            if (!hit || item.selected) {
              chosenY = ty;
              placedIso.push(box);
              break;
            }
          }
          if (chosenY === null) return;
          if (Math.abs(chosenY - item.y) > 4) {
            el('line', {
              x1: item.x, y1: item.y, x2: item.x, y2: chosenY,
              stroke: 'rgba(148,163,184,0.35)', 'stroke-width': '0.8',
            }, labelLayer);
          }
          el('rect', {
            x: item.x - bw / 2, y: chosenY - bh / 2, width: bw, height: bh, rx: 6.5,
            fill: item.selected ? 'rgba(37, 99, 235, 0.92)' : 'rgba(7, 11, 20, 0.9)',
            stroke: item.selected ? '#93c5fd' : item.stroke,
            'stroke-width': item.active || item.selected ? '1.2' : '0.75',
          }, labelLayer);
          const lbl = el('text', {
            x: item.x, y: chosenY + 2.4, 'text-anchor': 'middle',
            fill: '#f1f5f9', 'font-size': '7.2', 'font-weight': '600',
            'font-family': 'Manrope, system-ui, sans-serif',
          }, labelLayer);
          lbl.textContent = item.text;
        });

        // Unbound persisted expansion rooms annex (honest ledger visibility)
        const boundIds = new Set(rooms.map((r) => r.source_expansion_id).filter(Boolean));
        const extraExpansions = expansions.filter((ex) => !boundIds.has(ex.id));
        if (extraExpansions.length) {
          const annexLayer = el('g', { class: 'hq-iso-annex' }, camRoot);
          const axBase = c1.x + 36;
          const ayBase = c1.y + 38;
          const heading = el('text', {
            x: axBase, y: ayBase - 22,
            fill: '#a78bfa', 'font-size': '9', 'font-weight': '700', 'font-family': 'Syne, sans-serif',
          }, annexLayer);
          heading.textContent = 'GROWTH EXPANSIONS';
          extraExpansions.forEach((exp, i) => {
            drawExpansionIsoTile(annexLayer, exp, axBase + (i % 2) * 66, ayBase + Math.floor(i / 2) * 52, reduced);
          });
        }

        applyCameraTransform('iso');
      } else {
        // No floorplan exists — isometric expansion ledger fallback
        isoSvg.setAttribute('viewBox', '0 0 640 360');
        const camRoot = el('g', { class: 'hq-camera-root' }, isoSvg);
        expansions.forEach((room, i) => {
          const col = i % 4;
          const row = Math.floor(i / 4);
          const ix = 300 + (col - row) * 70;
          const iy = 100 + (col + row) * 38;
          drawExpansionIsoTile(camRoot, room, ix, iy, reduced);
        });
        applyCameraTransform('iso');
      }
    }

    function drawExpansionIsoTile(parent, room, ix, iy, reduced) {
      const furnitureApi = global.FSWorldFurniture;
      const built = room.status === 'built';
      const h = built ? 24 : 10;
      const kind = furnitureApi ? furnitureApi.furnitureKind(room.room_type || room.source_project || '') : 'desk';
      const theme = furnitureApi ? furnitureApi.themeFor(room.room_type || room.source_project || '') : {
        floorA: '#3b82f6', wallLeft: '#1e3a8a', wallRight: '#1d4ed8', trim: '#93c5fd',
      };
      const g = el('g', {
        'data-room-id': room.id,
        class: 'hq-room-group' + (built && !reduced ? ' iso-rise' : ''),
      }, parent);
      enableActivation(g, () => handleRoomSelect(room), room.room_type || room.status || room.id);
      g.addEventListener('mouseenter', (ev) => {
        showTooltip(ev, room.id, [
          `Status: ${room.status}`,
          `Source project: ${room.source_project || 'n/a'}`,
          `Contractor: ${room.contractor || 'pending'}`,
        ]);
      });
      g.addEventListener('mousemove', positionTooltip);
      g.addEventListener('mouseleave', hideTooltip);

      const hw = 42;
      const hh = 21;
      el('polygon', {
        points: `${ix - hw},${iy - h + hh} ${ix},${iy - h + hh * 2} ${ix},${iy + hh * 2} ${ix - hw},${iy + hh}`,
        fill: built ? theme.wallLeft : '#1a1630',
        stroke: built ? theme.trim : '#8b5cf6', 'stroke-width': '0.8',
      }, g);
      el('polygon', {
        points: `${ix + hw},${iy - h + hh} ${ix},${iy - h + hh * 2} ${ix},${iy + hh * 2} ${ix + hw},${iy + hh}`,
        fill: built ? theme.wallRight : '#161225',
        stroke: built ? theme.trim : '#8b5cf6', 'stroke-width': '0.8',
      }, g);
      el('polygon', {
        points: `${ix},${iy - h} ${ix + hw},${iy - h + hh} ${ix},${iy - h + hh * 2} ${ix - hw},${iy - h + hh}`,
        fill: built ? theme.floorA : '#2a2040',
        stroke: built ? theme.trim : '#8b5cf6', 'stroke-width': '1.1',
      }, g);

      if (built && furnitureApi) {
        const furniture = el('g', {
          class: 'iso-furniture',
          'data-furniture': kind,
          'data-room-id': room.id,
        }, g);
        furnitureApi.drawIsoFurniture(furniture, kind, ix, iy - h + hh, 0.82);
      }

      const label = el('text', {
        x: ix, y: iy - h + hh * 2 + 12, 'text-anchor': 'middle',
        fill: '#e8eef8', 'font-size': '8.5', 'font-weight': '600',
      }, g);
      label.textContent = (room.source_project || room.id) + ' · ' + room.status;
    }

    function renderPlan() {
      if (!floorSvg) return;
      floorSvg.innerHTML = '';
      state.roomCenters.plan.clear();
      renderStarfieldDefs(floorSvg, 'plan');

      const plan = activePlan();
      const rooms = plan ? activeFloorRooms() : [];
      const { byRoom, byWorker } = sessionsByRoomAndWorker();
      const gaps = unmetMap();
      const reduced = isReduced();
      const furnitureApi = global.FSWorldFurniture;
      const spriteApi = global.FSWorldSprites;

      const W = 820;
      const H = 500;
      floorSvg.setAttribute('viewBox', `0 0 ${W} ${H}`);
      const camRoot = el('g', { class: 'hq-camera-root' }, floorSvg);

      if (!plan) {
        const msg = el('text', {
          x: W / 2, y: H / 2, 'text-anchor': 'middle',
          fill: '#9aa8c0', 'font-size': '14', 'font-family': 'Manrope, sans-serif',
        }, camRoot);
        msg.textContent = 'No persisted floorplan. Use "Create default floorplan" to lay out department rooms.';
        applyCameraTransform('plan');
        return;
      }

      const padX = 36;
      const padY = 30;
      const cellW = (W - padX * 2) / plan.grid_cols;
      const cellH = (H - padY * 2) / plan.grid_rows;

      // Blueprint background deck
      el('rect', {
        x: padX, y: padY, width: W - padX * 2, height: H - padY * 2, rx: 10,
        fill: 'url(#plan-deck)', stroke: 'rgba(120,170,255,0.3)', 'stroke-width': '1.2',
      }, camRoot);

      const occupied = new Set();
      rooms.forEach((r) => {
        for (let x = r.grid_x; x < r.grid_x + r.width; x += 1) {
          for (let y = r.grid_y; y < r.grid_y + r.height; y += 1) {
            occupied.add(`${x},${y}`);
          }
        }
      });

      // Grid cells + coordinate rulers
      for (let gy = 0; gy < plan.grid_rows; gy += 1) {
        if (state.showGrid) {
          const ry = el('text', {
            x: padX - 10, y: padY + gy * cellH + cellH / 2 + 3,
            'text-anchor': 'end', fill: '#9aa8c0', 'font-size': '10',
          }, camRoot);
          ry.textContent = String(gy + 1);
        }
        for (let gx = 0; gx < plan.grid_cols; gx += 1) {
          if (gy === 0 && state.showGrid) {
            const rx = el('text', {
              x: padX + gx * cellW + cellW / 2, y: padY - 9,
              'text-anchor': 'middle', fill: '#9aa8c0', 'font-size': '10',
            }, camRoot);
            rx.textContent = colLabel(gx);
          }
          const isEmpty = !occupied.has(`${gx},${gy}`);
          const cell = el('rect', {
            x: padX + gx * cellW, y: padY + gy * cellH, width: cellW, height: cellH,
            fill: isEmpty && state.architectOpen && state.architectTool !== 'inspect'
              ? 'rgba(59,130,246,0.08)' : 'transparent',
            stroke: state.showGrid ? 'rgba(120,170,255,0.14)' : 'none',
            'stroke-width': '0.9',
            class: isEmpty && state.architectOpen ? 'hq-grid-cell-empty' : '',
          }, camRoot);
          if (isEmpty && state.architectOpen) {
            enableActivation(cell, () => handleEmptyCellClick(gx, gy), `Empty cell ${colLabel(gx)}${gy + 1}`);
          }
        }
      }

      // Rooms
      rooms.forEach((room) => {
        const x = padX + room.grid_x * cellW + 3;
        const y = padY + room.grid_y * cellH + 3;
        const w = room.width * cellW - 6;
        const h = room.height * cellH - 6;
        const kind = furnitureApi ? furnitureApi.furnitureKind(room.room_type) : 'desk';
        const theme = furnitureApi ? furnitureApi.themeFor(room.room_type) : { floorA: '#1d4ed8', trim: '#93c5fd' };
        const planned = room.status === 'planned';
        const dormant = room.department_initially_active === 0 || room.department_status === 'dormant' || room.status === 'inactive';
        const roomSessions = byRoom.get(room.id) || [];
        const deptGaps = room.department_id ? (gaps.get(room.department_id) || []) : [];

        state.roomCenters.plan.set(room.id, { x: x + w / 2, y: y + h / 2 });

        const g = el('g', {
          class: 'hq-room-group'
            + (state.selectedRoomId === room.id ? ' is-selected' : '')
            + (dormant ? ' is-dormant' : ''),
          'data-room-id': room.id,
        }, camRoot);
        enableActivation(g, () => handleRoomSelect(room), (room.label || room.room_type) + ' room');

        el('rect', {
          x, y, width: w, height: h, rx: 7,
          fill: planned ? 'rgba(42,32,64,0.75)' : theme.floorA,
          stroke: state.selectedRoomId === room.id ? '#ffffff' : (state.movingRoomId === room.id ? '#f5b942' : theme.trim),
          'stroke-width': state.selectedRoomId === room.id ? '2.2' : '1.3',
          'stroke-dasharray': planned ? '5 3' : null,
        }, g);

        if (state.showFurniture && furnitureApi) {
          furnitureApi.drawPlanFurniture(g, kind, x, y + 6, w, h - 10);
        }

        // Room title header (strictly clipped to room rectangle width so labels never overflow)
        const maxChars = Math.max(5, Math.floor((w - 14) / 5.8));
        const title = el('text', {
          x: x + 7, y: y + 14,
          fill: '#f8fafc', 'font-size': '9.5', 'font-weight': '700',
          'font-family': 'Manrope, sans-serif', 'pointer-events': 'none',
        }, g);
        const rawLabel = room.label || room.room_type;
        title.textContent = rawLabel.length > maxChars ? rawLabel.slice(0, maxChars - 1) + '…' : rawLabel;

        const subMax = Math.max(6, Math.floor((w - 14) / 4.6));
        const rawSub = room.room_type + (dormant ? ' · dormant' : '');
        const sub = el('text', {
          x: x + 7, y: y + 24,
          fill: '#cbd5e1', 'font-size': '7.2', 'pointer-events': 'none', opacity: '0.8',
        }, g);
        sub.textContent = rawSub.length > subMax ? rawSub.slice(0, subMax - 1) + '…' : rawSub;

        if (deptGaps.length) {
          el('circle', { cx: x + w - 9, cy: y + 10, r: 4, fill: '#f5b942' }, g);
        }

        if (state.showActivity && roomSessions.length) {
          el('circle', {
            cx: x + w - 10, cy: y + 10, r: Math.min(7, 4.5 + roomSessions.length * 0.8),
            class: 'activity-badge' + (reduced ? '' : ' activity-pulse'),
            'aria-label': roomSessions.length + ' active session' + (roomSessions.length === 1 ? '' : 's'),
          }, g);
        }

        // Layered sprites in 2D Plan
        if (state.showWorkers && spriteApi && (room.workers || []).length) {
          (room.workers || []).slice(0, 5).forEach((worker, idx) => {
            const wx = x + 18 + idx * 24;
            const wy = y + h - 15;
            const actKind = byWorker.get(worker.employee_id) || (roomSessions[0] && roomSessions[0].kind) || null;
            const sg = spriteApi.createSpriteGroup(worker, {
              x: Math.min(x + w - 14, wx),
              y: wy,
              scale: 0.56,
              activityKind: state.showActivity ? actKind : null,
              reducedMotion: reduced,
              showNameplate: false,
            });
            sg.setAttribute('data-worker-id', worker.employee_id);
            enableActivation(sg, (event) => {
              if (event && event.stopPropagation) event.stopPropagation();
              state.selectedWorkerId = worker.employee_id;
              if (appTakes('person', worker.employee_id)) return;
              onOpenWorker(worker.employee_id);
            }, worker.display_name || worker.employee_id);
            g.appendChild(sg);
          });
        }
      });

      const arcsLayer = el('g', { class: 'hq-plan-arcs', 'pointer-events': 'none' }, camRoot);
      drawCollabArcs(arcsLayer, 'plan');
      applyCameraTransform('plan');
    }

    function renderMinimap() {
      if (!minimapSvg) return;
      minimapSvg.innerHTML = '';
      const plan = activePlan();
      if (!plan) return;
      const rooms = activeFloorRooms();
      const { byRoom } = sessionsByRoomAndWorker();
      const furnitureApi = global.FSWorldFurniture;
      minimapSvg.setAttribute('viewBox', `0 0 ${plan.grid_cols * 14} ${plan.grid_rows * 14}`);
      el('rect', {
        x: 0, y: 0, width: plan.grid_cols * 14, height: plan.grid_rows * 14,
        fill: '#070b14', stroke: 'rgba(120,170,255,0.2)', 'stroke-width': '0.8',
      }, minimapSvg);
      rooms.forEach((r) => {
        const theme = furnitureApi ? furnitureApi.themeFor(r.room_type) : { accent: '#3b82f6' };
        const hasAct = (byRoom.get(r.id) || []).length > 0;
        const rect = el('rect', {
          x: r.grid_x * 14 + 1, y: r.grid_y * 14 + 1,
          width: r.width * 14 - 2, height: r.height * 14 - 2, rx: 2,
          fill: hasAct ? '#f5b942' : theme.accent,
          stroke: state.selectedRoomId === r.id ? '#ffffff' : 'none',
          'stroke-width': '1.2',
          opacity: '0.88',
          style: 'cursor:pointer',
        }, minimapSvg);
        rect.addEventListener('click', () => handleRoomSelect(r));
      });
    }

    function sync3DState() {
      if (!world3d) return;
      const plan = activePlan();
      const rooms = plan ? activeFloorRooms() : [];
      const expansions = (state.data && state.data.expansions) || [];
      const { byRoom, byWorker } = sessionsByRoomAndWorker();
      world3d.setOptions({
        showFurniture: state.showFurniture,
        showWorkers: state.showWorkers,
        showActivity: state.showActivity,
        showGrid: state.showGrid,
        showLabels: state.showLabels,
        reducedMotion: isReduced(),
        architectMode: state.architectOpen,
        architectTool: state.architectTool,
        selectedRoomId: state.selectedRoomId,
      });
      world3d.setData({
        plan,
        rooms,
        expansions,
        activity: state.showActivity ? state.activity : [],
        activityByRoom: byRoom,
        activityByWorker: byWorker,
        unmetByDept: unmetMap(),
        selectedRoomId: state.selectedRoomId,
      });
    }

    function render() {
      applyReducedMotionClass();
      syncFloorSelector();
      sync3DState();
      renderIsometric();
      renderPlan();
      renderMinimap();
      updateTickerStats();
    }

    async function placeRoomFromForm(event) {
      if (event) event.preventDefault();
      const plan = activePlan();
      if (!plan) {
        if (architectStatus) architectStatus.textContent = ' Create a floorplan first.';
        return;
      }
      if (!state.orgWriteEnabled) {
        if (architectStatus) architectStatus.textContent = ' organization.write required.';
        return;
      }
      const dept = (document.getElementById('hq-arch-dept') || {}).value || '';
      const roomType = (document.getElementById('hq-arch-type') || {}).value || 'boardroom';
      const label = (document.getElementById('hq-arch-label') || {}).value || '';
      const gx = Number((document.getElementById('hq-arch-x') || {}).value || 0);
      const gy = Number((document.getElementById('hq-arch-y') || {}).value || 0);
      const w = Number((document.getElementById('hq-arch-w') || {}).value || 1);
      const h = Number((document.getElementById('hq-arch-h') || {}).value || 1);
      const cap = Number((document.getElementById('hq-arch-cap') || {}).value || 1);
      const statusVal = (document.getElementById('hq-arch-status') || {}).value || 'active';

      const payload = {
        room_type: roomType.trim(),
        grid_x: gx,
        grid_y: gy,
        width: w,
        height: h,
        capacity: cap,
        status: statusVal,
      };
      if (dept.trim()) payload.department_id = dept.trim();
      if (label.trim()) payload.label = label.trim();

      const res = await fetch('/api/v1/floorplans/' + encodeURIComponent(plan.id) + '/rooms', {
        method: 'POST',
        headers: Object.assign({
          'Content-Type': 'application/json',
          'Idempotency-Key': 'desk-arch-place-' + Date.now(),
        }, getHeaders()),
        body: JSON.stringify({ payload }),
      });
      if (res.status === 403) {
        onOrgWriteRevoked();
        if (architectStatus) architectStatus.textContent = ' 403: organization.write required.';
        return;
      }
      const text = await res.text();
      if (!res.ok) {
        if (architectStatus) architectStatus.textContent = ' Error: ' + text;
        return;
      }
      if (architectStatus) architectStatus.textContent = ` Room placed at ${colLabel(gx)}${gy + 1}.`;
      await onReloadAll();
    }

    async function moveRoomTo(floorplanId, roomId, gx, gy) {
      if (!state.orgWriteEnabled) return;
      const res = await fetch(
        '/api/v1/floorplans/' + encodeURIComponent(floorplanId) + '/rooms/' + encodeURIComponent(roomId),
        {
          method: 'PATCH',
          headers: Object.assign({
            'Content-Type': 'application/json',
            'Idempotency-Key': 'desk-arch-move-' + roomId + '-' + Date.now(),
          }, getHeaders()),
          body: JSON.stringify({ payload: { grid_x: gx, grid_y: gy } }),
        }
      );
      if (res.status === 403) {
        onOrgWriteRevoked();
        if (architectStatus) architectStatus.textContent = ' 403: organization.write required.';
        return;
      }
      const text = await res.text();
      if (!res.ok) {
        if (architectStatus) architectStatus.textContent = ' Move rejected: ' + text;
        return;
      }
      state.movingRoomId = null;
      if (architectStatus) architectStatus.textContent = ` Room moved to ${colLabel(gx)}${gy + 1}.`;
      await onReloadAll();
    }

    async function removeRoom(floorplanId, roomId) {
      if (!state.orgWriteEnabled) return { ok: false, message: 'organization.write required.' };
      const res = await fetch(
        '/api/v1/floorplans/' + encodeURIComponent(floorplanId) + '/rooms/' + encodeURIComponent(roomId),
        {
          method: 'DELETE',
          headers: Object.assign({
            'Content-Type': 'application/json',
            'Idempotency-Key': 'desk-arch-del-' + roomId + '-' + Date.now(),
          }, getHeaders()),
          body: JSON.stringify({ payload: {} }),
        }
      );
      if (res.status === 403) {
        onOrgWriteRevoked();
        return { ok: false, message: '403: organization.write required.' };
      }
      const text = await res.text();
      if (!res.ok) return { ok: false, message: text };
      state.selectedRoomId = null;
      await onReloadAll();
      return { ok: true, message: 'Room removed.' };
    }

    function setElHidden(node, hide) {
      if (!node) return;
      node.hidden = !!hide;
      if (hide) node.setAttribute('hidden', '');
      else node.removeAttribute('hidden');
      node.style.display = hide ? 'none' : '';
    }

    function scheduleReload() {
      if (Date.now() - state.lastDataAt < 3500) return;
      if (state.reloadTimer) clearTimeout(state.reloadTimer);
      state.reloadTimer = setTimeout(() => {
        state.reloadTimer = null;
        if (Date.now() - state.lastDataAt < 3200) return;
        onReloadAll();
      }, 750);
    }

    async function primeEventCursor(hdrs) {
      if (state.lastEventCursor > 0) return;
      let cursor = 0;
      let lastItem = null;
      for (let i = 0; i < 10; i += 1) {
        const pageRes = await fetch('/api/v1/events?cursor=' + cursor + '&limit=200', {
          headers: hdrs,
          credentials: 'same-origin',
        });
        if (!pageRes.ok) break;
        const page = await pageRes.json();
        const items = page.items || [];
        if (items.length) lastItem = items[items.length - 1];
        if (!page.next_cursor || page.next_cursor <= cursor) break;
        cursor = page.next_cursor;
        if (items.length < 200) break;
      }
      state.lastEventCursor = cursor;
      if (lastItem && tickerEl) {
        tickerEl.textContent = `Event #${lastItem.seq}: ${lastItem.kind} @ ${lastItem.at}`;
      }
      if (lastItem) pushLiveEvent(lastItem);
    }

    // Authenticated SSE stream reader using fetch() (supports both fs-tech.io HttpOnly cookies and Bearer tokens)
    function cleanupStream() {
      state.unloading = true;
      if (state.sseReconnectTimer) {
        clearTimeout(state.sseReconnectTimer);
        state.sseReconnectTimer = null;
      }
      if (state.reloadTimer) {
        clearTimeout(state.reloadTimer);
        state.reloadTimer = null;
      }
      if (state.sseAbort) {
        state.sseAbort.abort();
        state.sseAbort = null;
      }
      state.sseConnected = false;
    }
    window.addEventListener('pagehide', cleanupStream);
    window.addEventListener('beforeunload', cleanupStream);

    async function connectEventStream() {
      if (state.unloading) return;
      if (state.sseReconnectTimer) {
        clearTimeout(state.sseReconnectTimer);
        state.sseReconnectTimer = null;
      }
      if (state.sseAbort) state.sseAbort.abort();
      const hdrs = getHeaders() || {};
      const hasBearer = Boolean(hdrs.Authorization && hdrs.Authorization !== 'Bearer ');
      const hasCookieAuth = Boolean(window.__FS_CORP_AUTH_READY__);
      if (!hasBearer && !hasCookieAuth) return;
      const controller = new AbortController();
      state.sseAbort = controller;
      try {
        await primeEventCursor(hdrs);
        const res = await fetch('/api/v1/events/stream?cursor=' + state.lastEventCursor, {
          headers: hdrs,
          credentials: 'same-origin',
          signal: controller.signal,
        });
        if (!res.ok || !res.body) throw new Error('Stream unavailable');
        state.sseConnected = true;
        if (liveDot) liveDot.classList.remove('is-polling');
        if (liveText) liveText.textContent = 'Live stream';
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          let idx;
          while ((idx = buffer.indexOf('\n\n')) >= 0) {
            const chunk = buffer.slice(0, idx);
            buffer = buffer.slice(idx + 2);
            const dataLine = chunk.split('\n').find((l) => l.startsWith('data: '));
            if (!dataLine) continue;
            try {
              const ev = JSON.parse(dataLine.slice(6));
              if (ev.seq && ev.seq <= state.lastEventCursor) continue;
              if (ev.seq && ev.seq > state.lastEventCursor) state.lastEventCursor = ev.seq;
              if (tickerEl) {
                tickerEl.textContent = `Event #${ev.seq}: ${ev.kind}` + (ev.room_id ? ` · room ${ev.room_id.slice(0, 8)}` : '') + ` @ ${ev.at}`;
              }
              pushLiveEvent(ev);
              if (global.FSHqAudio) global.FSHqAudio.playForEvent(ev);
              if (ev.kind?.startsWith('meeting.')) window.dispatchEvent(new Event('hq-meeting'));
              if (
                ev.kind && (
                  ev.kind.startsWith('floorplan.') ||
                  ev.kind.startsWith('worker.') ||
                  ev.kind.startsWith('room.') ||
                  ev.kind.startsWith('expansion.') ||
                  ev.kind.startsWith('owner.') ||
                  ev.kind.startsWith('cross_department.') ||
                  ev.kind.startsWith('project.') ||
                  ev.kind.startsWith('task.') ||
                  ev.kind.startsWith('quality.') ||
                  ev.kind === 'recruiting.candidate_hired'
                )
              ) {
                scheduleReload();
              }
            } catch (e) { /* ignore malformed frame */ }
          }
        }
        if (controller.signal.aborted || state.unloading) return;
        state.sseConnected = false;
        if (liveDot) liveDot.classList.add('is-polling');
        if (liveText) liveText.textContent = 'Polling (10s)';
        state.sseReconnectTimer = setTimeout(() => {
          state.sseReconnectTimer = null;
          if (!state.unloading && state.sseAbort === controller) connectEventStream();
        }, 4000);
      } catch (err) {
        if (controller.signal.aborted || state.unloading) return;
        state.sseConnected = false;
        if (liveDot) liveDot.classList.add('is-polling');
        if (liveText) liveText.textContent = 'Polling (10s)';
        state.sseReconnectTimer = setTimeout(() => {
          state.sseReconnectTimer = null;
          if (!state.unloading && state.sseAbort === controller) connectEventStream();
        }, 8000);
      }
    }

    // Wire pan & zoom pointer interactions
    function bindCanvasPointer(svg, mode) {
      if (!svg) return;
      svg.addEventListener('pointerdown', (ev) => {
        if (ev.button !== 0) return;
        if (ev.target && ev.target.closest && ev.target.closest('[data-room-id],[data-worker-id],.hq-grid-cell-empty')) {
          return;
        }
        state.drag = { mode, startX: ev.clientX, startY: ev.clientY, origX: state.camera[mode].x, origY: state.camera[mode].y };
        svg.classList.add('is-panning');
        if (svg.setPointerCapture) svg.setPointerCapture(ev.pointerId);
      });
      svg.addEventListener('pointermove', (ev) => {
        if (!state.drag || state.drag.mode !== mode) return;
        state.camera[mode].x = state.drag.origX + (ev.clientX - state.drag.startX);
        state.camera[mode].y = state.drag.origY + (ev.clientY - state.drag.startY);
        applyCameraTransform(mode);
      });
      const endDrag = () => {
        if (state.drag && state.drag.mode === mode) {
          state.drag = null;
          svg.classList.remove('is-panning');
        }
      };
      svg.addEventListener('pointerup', endDrag);
      svg.addEventListener('pointercancel', endDrag);
      svg.addEventListener('wheel', (ev) => {
        ev.preventDefault();
        const factor = ev.deltaY < 0 ? 1.12 : 0.89;
        zoomCamera(factor);
      }, { passive: false });
    }

    function bindControls() {
      bindCanvasPointer(isoSvg, 'iso');
      bindCanvasPointer(floorSvg, 'plan');

      const zoomIn = document.getElementById('hq-zoom-in');
      const zoomOut = document.getElementById('hq-zoom-out');
      const zoomFit = document.getElementById('hq-zoom-fit');
      const expandBtn = document.getElementById('hq-expand-btn');
      const fullBtn = document.getElementById('hq-fullscreen-btn');
      const liveFeedToggle = document.getElementById('hq-live-feed-toggle');
      if (zoomIn) zoomIn.addEventListener('click', () => zoomCamera(1.2));
      if (zoomOut) zoomOut.addEventListener('click', () => zoomCamera(0.84));
      if (zoomFit) zoomFit.addEventListener('click', () => { close3DHuds(true); fitCamera(); });
      if (expandBtn && stageEl) {
        expandBtn.addEventListener('click', toggleFullscreenStage);
      }
      if (fullBtn && stageEl) {
        fullBtn.addEventListener('click', toggleFullscreenStage);
      }
      document.addEventListener('fullscreenchange', () => {
        if (!stageEl) return;
        const inNative = document.fullscreenElement === stageEl;
        if (!inNative && stageEl.classList.contains('is-fullscreen')) {
          stageEl.classList.remove('is-fullscreen', 'is-expanded');
          if (fullBtn) { fullBtn.textContent = 'Full Screen'; fullBtn.classList.remove('active'); }
          if (expandBtn) expandBtn.textContent = 'Expand';
        }
        if (world3d && state.mode === '3d') {
          requestAnimationFrame(() => world3d.resize());
        }
      });
      document.querySelectorAll('[data-hq-size]').forEach((btn) => {
        btn.addEventListener('click', () => {
          if (stageEl && stageEl.classList.contains('is-fullscreen')) exitFullscreenStage();
          setStageSize(btn.getAttribute('data-hq-size') || 'standard');
        });
      });
      if (liveFeedToggle && liveFeedEl) {
        liveFeedToggle.addEventListener('click', () => {
          const collapsed = liveFeedEl.classList.toggle('is-collapsed');
          liveFeedToggle.textContent = collapsed ? 'Expand' : 'Hide';
        });
      }
      if (global.FSHqAudio) {
        if (audioToggleBtn) {
          audioToggleBtn.addEventListener('click', () => {
            global.FSHqAudio.toggleMuted();
          });
        }
        if (audioMixerBtn && audioPopoverEl) {
          audioMixerBtn.addEventListener('click', () => {
            const nextHidden = !audioPopoverEl.hidden;
            audioPopoverEl.hidden = nextHidden;
            audioMixerBtn.setAttribute('aria-expanded', String(!nextHidden));
            if (!nextHidden) renderAudioControls();
          });
        }
        if (audioPopoverCloseBtn && audioPopoverEl) {
          audioPopoverCloseBtn.addEventListener('click', () => {
            audioPopoverEl.hidden = true;
            if (audioMixerBtn) audioMixerBtn.setAttribute('aria-expanded', 'false');
          });
        }
        if (audioSfxChk) {
          audioSfxChk.addEventListener('change', () => global.FSHqAudio.setSfxEnabled(audioSfxChk.checked));
        }
        if (audioVoiceChk) {
          audioVoiceChk.addEventListener('change', () => global.FSHqAudio.setVoiceEnabled(audioVoiceChk.checked));
        }
        if (audioVolRange) {
          audioVolRange.addEventListener('input', () => global.FSHqAudio.setVolume(Number(audioVolRange.value) / 100));
        }
        if (audioSkipBtn) {
          audioSkipBtn.addEventListener('click', () => global.FSHqAudio.skipCurrent());
        }
        if (audioStopBtn) {
          audioStopBtn.addEventListener('click', () => global.FSHqAudio.stopSpeech(true));
        }
        renderAudioControls();
      }
      if (stageResizer && stageEl) {
        let resizing = false;
        let startY = 0;
        let startH = 0;
        stageResizer.addEventListener('pointerdown', (ev) => {
          if (stageEl.classList.contains('is-fullscreen')) return;
          resizing = true;
          startY = ev.clientY;
          startH = stageEl.getBoundingClientRect().height;
          stageResizer.classList.add('is-resizing');
          if (stageResizer.setPointerCapture) stageResizer.setPointerCapture(ev.pointerId);
        });
        stageResizer.addEventListener('pointermove', (ev) => {
          if (!resizing) return;
          const nextH = Math.max(320, Math.min(Math.round(window.innerHeight * 0.92), Math.round(startH + (ev.clientY - startY))));
          stageEl.classList.remove('size-compact', 'size-standard', 'size-theater');
          stageEl.style.setProperty('height', nextH + 'px', 'important');
          if (world3d && state.mode === '3d') world3d.resize();
        });
        const stopResize = () => {
          if (!resizing) return;
          resizing = false;
          stageResizer.classList.remove('is-resizing');
        };
        stageResizer.addEventListener('pointerup', stopResize);
        stageResizer.addEventListener('pointercancel', stopResize);
      }
      if (typeof ResizeObserver === 'function' && stageEl && world3d) {
        const ro = new ResizeObserver(() => {
          if (state.mode === '3d') world3d.resize();
        });
        ro.observe(stageEl);
      }
      document.querySelectorAll('[data-hq-3d-preset]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const preset = btn.getAttribute('data-hq-3d-preset') || 'orbit';
          state.preset3d = preset;
          document.querySelectorAll('[data-hq-3d-preset]').forEach((b) => {
            b.classList.toggle('active', b === btn);
          });
          if (world3d) world3d.setPreset(preset);
        });
      });
      document.querySelectorAll('[data-hq-3d-theme]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const theme = btn.getAttribute('data-hq-3d-theme') || 'cosmic';
          state.lighting3d = theme;
          document.querySelectorAll('[data-hq-3d-theme]').forEach((b) => {
            b.classList.toggle('active', b === btn);
          });
          if (world3d) world3d.setLighting(theme);
        });
      });
      const autoOrbitBtn = document.getElementById('hq-3d-autorotate');
      if (autoOrbitBtn) {
        autoOrbitBtn.addEventListener('click', () => {
          if (!world3d) return;
          const active = world3d.toggleAutoOrbit();
          autoOrbitBtn.classList.toggle('active', !!active);
        });
      }
      if (floorSelect) {
        floorSelect.addEventListener('change', () => {
          state.selectedFloorplanId = floorSelect.value || null;
          fitCamera('3d');
          fitCamera('iso');
          fitCamera('plan');
          render();
        });
      }

      // Layer toggles
      document.querySelectorAll('[data-hq-layer]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const layer = btn.getAttribute('data-hq-layer');
          if (layer === 'furniture') state.showFurniture = !state.showFurniture;
          if (layer === 'workers') state.showWorkers = !state.showWorkers;
          if (layer === 'activity') state.showActivity = !state.showActivity;
          if (layer === 'grid') state.showGrid = !state.showGrid;
          if (layer === 'labels') state.showLabels = !state.showLabels;
          if (layer === 'motion') state.reducedMotion = !state.reducedMotion;
          btn.classList.toggle('active',
            layer === 'furniture' ? state.showFurniture
              : layer === 'workers' ? state.showWorkers
              : layer === 'activity' ? state.showActivity
              : layer === 'grid' ? state.showGrid
              : layer === 'labels' ? state.showLabels
              : state.reducedMotion);
          render();
        });
      });

      // Campus Edit Mode collapsible sidebar (hidden by default when viewing live)
      const editSidebar = document.getElementById('hq-edit-sidebar');
      const editSidebarToggle = document.getElementById('hq-edit-sidebar-toggle');
      const editSidebarClose = document.getElementById('hq-edit-sidebar-close');
      const campusLayout = document.getElementById('hq-campus-layout');
      function setEditSidebarOpen(open) {
        if (!editSidebar) return;
        const flag = !!open;
        editSidebar.hidden = !flag;
        if (campusLayout) campusLayout.classList.toggle('has-edit-sidebar', flag);
        if (editSidebarToggle) {
          editSidebarToggle.classList.toggle('active', flag);
          editSidebarToggle.setAttribute('aria-expanded', String(flag));
          editSidebarToggle.textContent = flag ? 'Done Editing' : 'Edit Campus';
        }
        if (!flag && state.architectOpen) {
          state.architectOpen = false;
          if (architectPanel) architectPanel.hidden = true;
          if (architectToggle) architectToggle.classList.remove('active');
          state.architectTool = 'inspect';
          state.movingRoomId = null;
          syncArchitectButtons();
        }
        render();
        setTimeout(() => { window.dispatchEvent(new Event('resize')); }, 60);
      }
      if (editSidebarToggle) {
        editSidebarToggle.addEventListener('click', () => {
          setEditSidebarOpen(editSidebar ? editSidebar.hidden : false);
        });
      }
      if (editSidebarClose) {
        editSidebarClose.addEventListener('click', () => setEditSidebarOpen(false));
      }

      // Architect mode controls
      if (architectToggle && architectPanel) {
        architectToggle.addEventListener('click', () => {
          if (!state.orgWriteEnabled) return;
          if (editSidebar && editSidebar.hidden) setEditSidebarOpen(true);
          state.architectOpen = !state.architectOpen;
          architectPanel.hidden = !state.architectOpen;
          architectToggle.classList.toggle('active', state.architectOpen);
          if (!state.architectOpen) {
            state.architectTool = 'inspect';
            state.movingRoomId = null;
          } else if (state.architectTool === 'inspect') {
            state.architectTool = 'add';
          }
          syncArchitectButtons();
          render();
        });
      }
      document.querySelectorAll('[data-arch-tool]').forEach((btn) => {
        btn.addEventListener('click', () => {
          state.architectTool = btn.getAttribute('data-arch-tool') || 'inspect';
          state.movingRoomId = null;
          syncArchitectButtons();
          if (architectStatus) {
            architectStatus.textContent =
              state.architectTool === 'add' ? 'Click any open grid tile, then click Place room.'
                : state.architectTool === 'move' ? 'Click a room to pick it up, then click a destination tile.'
                : 'Inspect mode active.';
          }
          render();
        });
      });
      const archForm = document.getElementById('hq-architect-form');
      if (archForm) archForm.addEventListener('submit', placeRoomFromForm);

      // Keyboard shortcuts when stage is focused
      if (stageEl) {
        stageEl.addEventListener('keydown', (ev) => {
          if (ev.target && ['INPUT', 'SELECT', 'TEXTAREA'].includes(ev.target.tagName)) return;
          if (state.mode === '3d' && world3d) {
            const k = ev.key.toLowerCase();
            if (['w', 'a', 's', 'd', 'q', 'e', 'arrowleft', 'arrowright', 'arrowup', 'arrowdown'].includes(k)) {
              ev.preventDefault();
              world3d.handleKeyDown(k);
              return;
            }
            if (k === 'r') { ev.preventDefault(); fitCamera('3d'); return; }
          }
          if (ev.key === '+' || ev.key === '=') { ev.preventDefault(); zoomCamera(1.15); }
          else if (ev.key === '-') { ev.preventDefault(); zoomCamera(0.86); }
          else if (ev.key === '0') { ev.preventDefault(); fitCamera(); }
          else if (ev.key === 'ArrowLeft') { ev.preventDefault(); panCamera(28, 0); }
          else if (ev.key === 'ArrowRight') { ev.preventDefault(); panCamera(-28, 0); }
          else if (ev.key === 'ArrowUp') { ev.preventDefault(); panCamera(0, 28); }
          else if (ev.key === 'ArrowDown') { ev.preventDefault(); panCamera(0, -28); }
          else if (ev.key === 'Escape') {
            state.movingRoomId = null;
            if (state.hudMode) {
              close3DHuds(true);
            } else if (stageEl.classList.contains('is-fullscreen') || stageEl.classList.contains('is-expanded')) {
              exitFullscreenStage();
            }
            render();
          }
        });
        stageEl.addEventListener('keyup', (ev) => {
          if (world3d) world3d.handleKeyUp(ev.key);
        });
      }
    }

    function syncArchitectButtons() {
      document.querySelectorAll('[data-arch-tool]').forEach((btn) => {
        btn.classList.toggle('active', btn.getAttribute('data-arch-tool') === state.architectTool);
      });
    }

    function populateArchitectDepartments(departments) {
      state.departments = departments || [];
      const deptSel = document.getElementById('hq-arch-dept');
      const typeSel = document.getElementById('hq-arch-type');
      if (deptSel && state.departments.length) {
        const cur = deptSel.value;
        deptSel.innerHTML = '<option value="">Shared / unassigned</option>';
        state.departments.forEach((d) => {
          const opt = document.createElement('option');
          opt.value = d.id;
          opt.textContent = d.name + ' (' + d.id + ')';
          deptSel.appendChild(opt);
        });
        if (cur) deptSel.value = cur;
      }
      if (typeSel && state.departments.length) {
        const cur = typeSel.value;
        const types = Array.from(new Set(state.departments.map((d) => d.room_type).filter(Boolean))).sort();
        typeSel.innerHTML = '';
        types.forEach((t) => {
          const opt = document.createElement('option');
          opt.value = t;
          opt.textContent = t;
          typeSel.appendChild(opt);
        });
        if (cur && types.includes(cur)) typeSel.value = cur;
      }
    }

    /** Render Worker Sprite Customizer & Profile Editor inside #worker-card */
    function renderWorkerStudio(container, card, options) {
      if (!container) return;
      container.innerHTML = '';
      const spriteApi = global.FSWorldSprites;
      const canWrite = !!state.orgWriteEnabled;
      const sets = state.spriteSets || [];
      const employeeId = card.identity.id;
      if (spriteApi && spriteApi.setAuthHeadersProvider) {
        spriteApi.setAuthHeadersProvider(getHeaders);
      }

      // Draft sprite state initialized from persisted worker sprite
      const existing = card.sprite;
      const initialSet = (existing && existing.sprite_set) || (sets[0] && sets[0].id) || 'default';
      const findSet = (id) => sets.find((s) => s.id === id) || sets[0] || {
        id: 'default', body: ['round'], allowed_palettes: ['cosmic'], layers: {},
      };
      let draft = {
        sprite_set: initialSet,
        body: (existing && existing.body) || findSet(initialSet).body[0] || 'round',
        palette: (existing && existing.palette) || findSet(initialSet).allowed_palettes[0] || 'cosmic',
        accessories: Object.assign({}, (existing && existing.accessories && !Array.isArray(existing.accessories)) ? existing.accessories : {}),
      };

      const previewHost = document.getElementById('worker-portrait-host');
      function updatePreview(useDraft) {
        if (!previewHost || !spriteApi) return;
        previewHost.innerHTML = '';
        const previewWorker = {
          employee_id: employeeId,
          display_name: card.identity.display_name,
          sprite: useDraft ? draft : card.sprite,
        };
        previewHost.appendChild(spriteApi.renderPortraitSvg(previewWorker, {
          size: 108,
          reducedMotion: isReduced(),
        }));
      }
      updatePreview(false);

      const studio = document.createElement('div');
      studio.className = 'hq-studio-section';
      const title = document.createElement('h3');
      title.textContent = 'Sprite Studio';
      studio.appendChild(title);

      if (!canWrite) {
        const note = document.createElement('p');
        note.className = 'muted';
        note.textContent = 'Sprite & profile edits require organization.write (HR or CEO).';
        studio.appendChild(note);
        container.appendChild(studio);
        return;
      }

      const controlsHost = document.createElement('div');
      const statusMsg = document.createElement('span');
      statusMsg.className = 'muted';

      function rebuildControls() {
        controlsHost.innerHTML = '';
        const spec = findSet(draft.sprite_set);
        if (!spec.body.includes(draft.body)) draft.body = spec.body[0];
        if (!spec.allowed_palettes.includes(draft.palette)) draft.palette = spec.allowed_palettes[0];

        const makePicker = (labelText, items, current, onPick) => {
          const row = document.createElement('div');
          row.className = 'hq-studio-row';
          const lbl = document.createElement('span');
          lbl.className = 'hq-studio-label';
          lbl.textContent = labelText;
          row.appendChild(lbl);
          const chips = document.createElement('div');
          chips.className = 'row';
          items.forEach((val) => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'chip' + (current === val ? ' active' : '');
            btn.textContent = val;
            btn.setAttribute('aria-pressed', String(current === val));
            if (labelText === 'Palette' && spriteApi.PALETTES?.[val]) {
              btn.style.borderLeft = '8px solid ' + spriteApi.PALETTES[val].primary;
            }
            btn.addEventListener('click', () => {
              onPick(val);
              rebuildControls();
              updatePreview(true);
            });
            chips.appendChild(btn);
          });
          row.appendChild(chips);
          controlsHost.appendChild(row);
        };

        makePicker('Sprite set', sets.map((s) => s.id), draft.sprite_set, (v) => {
          draft.sprite_set = v;
          draft.accessories = {};
        });
        makePicker('Body', spec.body, draft.body, (v) => { draft.body = v; });
        makePicker('Palette', spec.allowed_palettes, draft.palette, (v) => { draft.palette = v; });

        Object.keys(spec.layers || {}).forEach((layerName) => {
          const optionsList = ['none'].concat(spec.layers[layerName] || []);
          const cur = draft.accessories[layerName] || 'none';
          makePicker(layerName, optionsList, cur, (v) => {
            if (v === 'none') delete draft.accessories[layerName];
            else draft.accessories[layerName] = v;
          });
        });
      }
      rebuildControls();
      const original = JSON.stringify(draft);
      const choose = list => list[Math.floor(Math.random()*list.length)];
      const quick = document.createElement('div');
      quick.className = 'row';
      for (const action of ['Shuffle look','Reset look']) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'chip';
        btn.textContent = action;
        btn.onclick = () => {
          if (action === 'Reset look') draft = JSON.parse(original);
          else {
            const spec = findSet(draft.sprite_set);
            draft.body = choose(spec.body);
            draft.palette = choose(spec.allowed_palettes);
            draft.accessories = {};
            for (const [layer, items] of Object.entries(spec.layers)) {
              const value = choose([...items,null]);
              if (value) draft.accessories[layer] = value;
            }
          }
          rebuildControls();
          updatePreview(true);
        };
        quick.append(btn);
      }
      studio.append(quick,controlsHost);

      const saveRow = document.createElement('div');
      saveRow.className = 'row';
      const saveBtn = document.createElement('button');
      saveBtn.type = 'button';
      saveBtn.className = 'chip active';
      saveBtn.id = 'worker-save-sprite-btn';
      saveBtn.textContent = 'Save sprite';
      saveBtn.addEventListener('click', async () => {
        statusMsg.textContent = ' Saving…';
        const res = await fetch('/api/v1/workers/' + encodeURIComponent(employeeId) + '/sprite', {
          method: 'POST',
          headers: Object.assign({
            'Content-Type': 'application/json',
            'Idempotency-Key': 'desk-sprite-' + employeeId + '-' + Date.now(),
          }, getHeaders()),
          credentials: 'same-origin',
          body: JSON.stringify({ payload: draft }),
        });
        if (res.status === 403) {
          onOrgWriteRevoked();
          statusMsg.textContent = ' 403: HR or CEO authority required.';
          return;
        }
        if (!res.ok) {
          statusMsg.textContent = ' ' + await res.text();
          return;
        }
        statusMsg.textContent = ' Sprite saved.';
        await onReloadAll();
        if (options && options.onSaved) options.onSaved();
      });
      saveRow.appendChild(saveBtn);
      saveRow.appendChild(statusMsg);
      studio.appendChild(saveRow);

      // Custom sprite image uploader (PNG / WebP / JPEG)
      const imgSection = document.createElement('div');
      imgSection.className = 'hq-studio-row';
      imgSection.style.marginTop = '0.75rem';
      imgSection.style.paddingTop = '0.65rem';
      imgSection.style.borderTop = '1px solid rgba(148,163,184,0.18)';
      const imgLbl = document.createElement('span');
      imgLbl.className = 'hq-studio-label';
      imgLbl.textContent = 'Custom sprite image (PNG / WebP / JPEG)';
      imgSection.appendChild(imgLbl);

      const curCustom = existing && existing.custom_image ? existing.custom_image : null;
      const imgInfo = document.createElement('div');
      imgInfo.className = 'muted';
      imgInfo.style.fontSize = '0.82rem';
      imgInfo.style.marginBottom = '0.35rem';
      imgInfo.textContent = curCustom
        ? `Active custom image: ${curCustom.filename} (${curCustom.width}×${curCustom.height}, ${Math.round((curCustom.size_bytes || 0) / 1024)} KB)`
        : 'None uploaded — using layered sprite above. Upload a PNG, WebP, or JPEG (16–2048px, max 2 MB).';
      imgSection.appendChild(imgInfo);

      const imgRow = document.createElement('div');
      imgRow.className = 'row';
      const fileInput = document.createElement('input');
      fileInput.type = 'file';
      fileInput.accept = 'image/png,image/webp,image/jpeg';
      fileInput.id = 'worker-sprite-image-file';
      fileInput.style.maxWidth = '240px';
      let pendingDataUrl = null;
      let pendingFilename = null;

      const uploadBtn = document.createElement('button');
      uploadBtn.type = 'button';
      uploadBtn.className = 'chip active';
      uploadBtn.id = 'worker-upload-sprite-image-btn';
      uploadBtn.textContent = 'Upload image';
      uploadBtn.disabled = true;

      fileInput.addEventListener('change', () => {
        const f = fileInput.files && fileInput.files[0];
        if (!f) {
          pendingDataUrl = null;
          pendingFilename = null;
          uploadBtn.disabled = true;
          return;
        }
        pendingFilename = f.name;
        const reader = new FileReader();
        reader.onload = () => {
          pendingDataUrl = String(reader.result || '');
          uploadBtn.disabled = !pendingDataUrl;
          imgInfo.textContent = `Selected: ${f.name} (${Math.round(f.size / 1024)} KB) — click Upload image to save.`;
          if (previewHost && spriteApi && pendingDataUrl) {
            previewHost.innerHTML = '';
            previewHost.appendChild(spriteApi.renderPortraitSvg({
              employee_id: employeeId,
              display_name: card.identity.display_name,
              sprite: Object.assign({}, draft, { custom_image: { url: pendingDataUrl, sha256: 'preview-' + Date.now() } }),
            }, { size: 108, reducedMotion: isReduced() }));
          }
        };
        reader.readAsDataURL(f);
      });

      uploadBtn.addEventListener('click', async () => {
        if (!pendingDataUrl) return;
        statusMsg.textContent = ' Uploading custom sprite image…';
        uploadBtn.disabled = true;
        try {
          const res = await fetch('/api/v1/workers/' + encodeURIComponent(employeeId) + '/sprite-image', {
            method: 'POST',
            headers: Object.assign({
              'Content-Type': 'application/json',
              'Idempotency-Key': 'desk-sprite-img-' + employeeId + '-' + Date.now(),
            }, getHeaders()),
            credentials: 'same-origin',
            body: JSON.stringify({
              payload: { sprite_image_base64: pendingDataUrl, filename: pendingFilename || 'sprite.png' },
            }),
          });
          if (res.status === 403) {
            onOrgWriteRevoked();
            statusMsg.textContent = ' 403: HR or CEO authority required.';
            return;
          }
          if (!res.ok) {
            const errTxt = await res.text();
            statusMsg.textContent = ' ' + errTxt;
            uploadBtn.disabled = false;
            return;
          }
          statusMsg.textContent = ' Custom sprite image saved.';
          await onReloadAll();
          if (options && options.onSaved) options.onSaved();
        } catch (err) {
          statusMsg.textContent = ' Upload failed: ' + (err && err.message ? err.message : String(err));
          uploadBtn.disabled = false;
        }
      });

      imgRow.appendChild(fileInput);
      imgRow.appendChild(uploadBtn);

      if (curCustom) {
        const removeBtn = document.createElement('button');
        removeBtn.type = 'button';
        removeBtn.className = 'chip';
        removeBtn.id = 'worker-remove-sprite-image-btn';
        removeBtn.textContent = 'Remove custom image';
        removeBtn.addEventListener('click', async () => {
          statusMsg.textContent = ' Removing custom sprite image…';
          const res = await fetch('/api/v1/workers/' + encodeURIComponent(employeeId) + '/sprite-image', {
            method: 'DELETE',
            headers: Object.assign({
              'Idempotency-Key': 'desk-sprite-img-del-' + employeeId + '-' + Date.now(),
            }, getHeaders()),
            credentials: 'same-origin',
          });
          if (!res.ok) {
            statusMsg.textContent = ' ' + await res.text();
            return;
          }
          statusMsg.textContent = ' Custom sprite image removed.';
          await onReloadAll();
          if (options && options.onSaved) options.onSaved();
        });
        imgRow.appendChild(removeBtn);
      }

      imgSection.appendChild(imgRow);
      studio.appendChild(imgSection);
      container.appendChild(studio);
    }

    bindControls();

    return {
      setData(data) {
        state.data = data;
        state.lastDataAt = Date.now();
        populateArchitectDepartments((data && data.departments) || []);
        if (global.FSHqAudio && data && Array.isArray(data.rooms)) {
          const allWorkers = [];
          data.rooms.forEach((rm) => {
            (rm.workers || []).forEach((w) => {
              allWorkers.push({
                employee_id: w.employee_id || w.id,
                display_name: w.display_name || w.name || w.employee_id,
                department_id: rm.department_id || w.department_id || '',
                position_id: w.position_id || '',
              });
            });
          });
          if (allWorkers.length) global.FSHqAudio.registerEmployees(allWorkers);
        }
        render();
      },
      setActivity(items) {
        state.activity = items || [];
        render();
      },
      setSpriteSets(sets) {
        state.spriteSets = sets || [];
      },
      setMode(mode) {
        const effective = (mode === '3d' && !world3d) ? 'iso' : mode;
        state.mode = effective;
        setElHidden(canvas3d, effective !== '3d');
        setElHidden(isoSvg, effective !== 'iso');
        setElHidden(floorSvg, effective !== 'plan');
        setElHidden(roomListEl, effective !== 'list');
        if (controls3dEl) controls3dEl.hidden = effective !== '3d';
        if (world3d) {
          world3d.setActive(effective === '3d');
          if (effective === '3d') {
            sync3DState();
            requestAnimationFrame(() => world3d.resize());
          }
        }
        document.querySelectorAll('[data-hq-view]').forEach((btn) => {
          btn.classList.toggle('active', btn.getAttribute('data-hq-view') === effective);
        });
      },
      syncInspectorGrid,
      setOrgWriteEnabled(enabled) {
        state.orgWriteEnabled = !!enabled;
        if (architectToggle) architectToggle.disabled = !state.orgWriteEnabled;
        const placeBtn = document.getElementById('hq-arch-place-btn');
        if (placeBtn) placeBtn.disabled = !state.orgWriteEnabled;
        if (!state.orgWriteEnabled && architectPanel) {
          state.architectOpen = false;
          architectPanel.hidden = true;
          if (architectToggle) architectToggle.classList.remove('active');
        }
      },
      getActivePlan: activePlan,
      removeRoom,
      renderWorkerStudio,
      connectEventStream,
      fitCamera,
      render,
      setStageSize,
      toggleFullscreenStage,
      zoomToRoomById,
      viewTable() {
        const table = (state.data?.rooms || []).find(r => r.room_type === 'boardroom' && r.status === 'active');
        if (table && world3d) world3d.zoomIntoRoom(table);
      },
      speak(id, text, meta) {
        world3d?.setWorkerBubble(id, text, 10000, true);
        if (global.FSHqAudio && id && text) {
          global.FSHqAudio.speakEmployee({
            employeeId: id,
            name: (meta && meta.name) || id,
            departmentId: (meta && meta.departmentId) || '',
            text,
            turnKey: (meta && meta.turnKey) || undefined,
            meeting: meta ? Boolean(meta.meeting) : true,
          });
        }
      },
      open3DRoomHud,
      open3DWorkerHud,
      close3DHuds,
      resize3D() {
        if (world3d && state.mode === '3d') {
          requestAnimationFrame(() => world3d.resize());
        }
      },
    };
  }

  global.FSWorldEngine = { create: createWorldEngine };
})(window);
