/* FS-Corporation — Interactive 3D Corporate Headquarters Engine (Zero-CDN HiDPI Canvas 3D).
 * Strict projection of persisted floorplans, rooms, workers, sprites, and SSE activity sessions.
 * Never invents operational state, rooms, workers, or occupancy.
 */
(function (global) {
  'use strict';

  const CELL_SIZE = global.FSCampus.size;
  const WALL_H_ACTIVE = 1.42;
  const WALL_H_PLANNED = 0.48;
  const FRONT_CURB_H = 0.24;

  const ROOM_PALETTES = {
    executive:   { floor: '#1b2b4a', accent: '#60a5fa', wall: '#13203a', furniture: '#93c5fd', glow: 'rgba(96,165,250,0.45)' },
    boardroom:   { floor: '#1b2b4a', accent: '#60a5fa', wall: '#13203a', furniture: '#93c5fd', glow: 'rgba(96,165,250,0.45)' },
    engineering: { floor: '#132a3e', accent: '#38bdf8', wall: '#0e1f30', furniture: '#7dd3fc', glow: 'rgba(56,189,248,0.45)' },
    software:    { floor: '#132a3e', accent: '#38bdf8', wall: '#0e1f30', furniture: '#7dd3fc', glow: 'rgba(56,189,248,0.45)' },
    quality:     { floor: '#102e2b', accent: '#34d399', wall: '#0b2220', furniture: '#6ee7b7', glow: 'rgba(52,211,153,0.45)' },
    marketing:   { floor: '#2a1b47', accent: '#c084fc', wall: '#1d1233', furniture: '#d8b4fe', glow: 'rgba(192,132,252,0.45)' },
    campaign:    { floor: '#2a1b47', accent: '#c084fc', wall: '#1d1233', furniture: '#d8b4fe', glow: 'rgba(192,132,252,0.45)' },
    finance:     { floor: '#2a2414', accent: '#fbbf24', wall: '#1f1a0d', furniture: '#fde68a', glow: 'rgba(251,191,36,0.42)' },
    security:    { floor: '#2b1628', accent: '#fb7185', wall: '#1f0f1d', furniture: '#fda4af', glow: 'rgba(251,113,133,0.45)' },
    art:         { floor: '#2f1938', accent: '#f472b6', wall: '#221129', furniture: '#f9a8d4', glow: 'rgba(244,114,182,0.45)' },
    creative:    { floor: '#2f1938', accent: '#f472b6', wall: '#221129', furniture: '#f9a8d4', glow: 'rgba(244,114,182,0.45)' },
    hardware:    { floor: '#152b34', accent: '#22d3ee', wall: '#0f1f26', furniture: '#67e8f9', glow: 'rgba(34,211,238,0.45)' },
    lab:         { floor: '#152b34', accent: '#22d3ee', wall: '#0f1f26', furniture: '#67e8f9', glow: 'rgba(34,211,238,0.45)' },
    people:      { floor: '#192c27', accent: '#2dd4bf', wall: '#11201c', furniture: '#99f6e4', glow: 'rgba(45,212,191,0.42)' },
    hr:          { floor: '#192c27', accent: '#2dd4bf', wall: '#11201c', furniture: '#99f6e4', glow: 'rgba(45,212,191,0.42)' },
    operations:  { floor: '#1a253c', accent: '#818cf8', wall: '#121a2c', furniture: '#a5b4fc', glow: 'rgba(129,140,248,0.42)' },
    it:          { floor: '#1a253c', accent: '#818cf8', wall: '#121a2c', furniture: '#a5b4fc', glow: 'rgba(129,140,248,0.42)' },
    research:    { floor: '#1d2642', accent: '#a78bfa', wall: '#141b30', furniture: '#c4b5fd', glow: 'rgba(167,139,250,0.45)' },
    product:     { floor: '#182b44', accent: '#38bdf8', wall: '#111f32', furniture: '#bae6fd', glow: 'rgba(56,189,248,0.42)' },
    legal:       { floor: '#242334', accent: '#94a3b8', wall: '#191826', furniture: '#cbd5e1', glow: 'rgba(148,163,184,0.38)' },
    support:     { floor: '#152c36', accent: '#34d399', wall: '#0f2028', furniture: '#a7f3d0', glow: 'rgba(52,211,153,0.42)' },
    sales:       { floor: '#2b2218', accent: '#fb923c', wall: '#1f1811', furniture: '#fed7aa', glow: 'rgba(251,146,60,0.42)' },
  };

  const SPRITE_COLORS = {
    lagoon: { outfit:'#0891b2', hair:'#083344', skin:'#c98e63', accent:'#a5f3fc' },
    orchid: { outfit:'#c026d3', hair:'#331237', skin:'#e7bca2', accent:'#f5d0fe' },
    copper: { outfit:'#ea580c', hair:'#371b10', skin:'#a76e50', accent:'#fed7aa' },
    cosmic:      { outfit: '#3b82f6', hair: '#1e293b', skin: '#f1c29b', accent: '#93c5fd' },
    aurora:      { outfit: '#10b981', hair: '#1f2937', skin: '#e8b490', accent: '#6ee7b7' },
    amber:       { outfit: '#f59e0b', hair: '#3b2414', skin: '#d89b72', accent: '#fde68a' },
    ultraviolet: { outfit: '#8b5cf6', hair: '#1e1b4b', skin: '#f3ccb0', accent: '#c4b5fd' },
    violet:      { outfit: '#8b5cf6', hair: '#1e1b4b', skin: '#f3ccb0', accent: '#c4b5fd' },
    crimson:     { outfit: '#f43f5e', hair: '#18181b', skin: '#eac09d', accent: '#fda4af' },
    neutral:     { outfit: '#64748b', hair: '#0f172a', skin: '#dfad88', accent: '#cbd5e1' },
    slate:       { outfit: '#64748b', hair: '#0f172a', skin: '#dfad88', accent: '#cbd5e1' },
    midnight:    { outfit: '#334155', hair: '#090d16', skin: '#eab995', accent: '#60a5fa' },
    gold:        { outfit: '#d97706', hair: '#291d12', skin: '#e3b089', accent: '#fcd34d' },
  };

  const LIGHTING_THEMES = {
    cosmic: {
      skyTop: '#0d0e11',
      skyBot: '#0d0e11',
      podiumTop: '#17181c',
      podiumSide: '#111216',
      gridStroke: 'rgba(255, 255, 255, 0.05)',
      ambient: 0.52,
      lightDir: [-0.55, 0.78, -0.45],
      wireframe: false,
      stars: false,
    },
    dusk: {
      skyTop: '#0b1022',
      skyBot: '#1d1c36',
      podiumTop: '#161b2e',
      podiumSide: '#0c101d',
      gridStroke: 'rgba(251, 191, 36, 0.16)',
      ambient: 0.58,
      lightDir: [0.6, 0.72, -0.35],
      wireframe: false,
      stars: true,
    },
    blueprint: {
      skyTop: '#041224',
      skyBot: '#092340',
      podiumTop: '#071b33',
      podiumSide: '#041122',
      gridStroke: 'rgba(56, 189, 248, 0.28)',
      ambient: 0.72,
      lightDir: [-0.4, 0.85, -0.35],
      wireframe: true,
      stars: false,
    },
  };

  function hexToRgb(hex) {
    if (String(hex).startsWith('rgb')) return hex.match(/\d+/g).slice(0,3).map(Number);
    const clean = String(hex || '#3b82f6').replace('#', '');
    const full = clean.length === 3 ? clean.split('').map(c => c + c).join('') : clean;
    const num = parseInt(full, 16);
    if (Number.isNaN(num)) return [59, 130, 246];
    return [(num >> 16) & 255, (num >> 8) & 255, num & 255];
  }

  function shadeHex(hex, factor, alpha) {
    const [r, g, b] = hexToRgb(hex);
    const cr = Math.max(0, Math.min(255, Math.round(r * factor)));
    const cg = Math.max(0, Math.min(255, Math.round(g * factor)));
    const cb = Math.max(0, Math.min(255, Math.round(b * factor)));
    if (alpha !== undefined && alpha < 1) return `rgba(${cr},${cg},${cb},${alpha})`;
    return `rgb(${cr},${cg},${cb})`;
  }

  function paletteForRoom(roomType) {
    const key = String(roomType || 'executive').toLowerCase();
    for (const k of Object.keys(ROOM_PALETTES)) {
      if (key.includes(k)) return ROOM_PALETTES[k];
    }
    return ROOM_PALETTES.executive;
  }

  function roomKindKey(roomType) {
    const t = String(roomType || '').toLowerCase();
    if (t.includes('market') || t.includes('campaign') || t.includes('brand') || t.includes('growth')) return 'marketing';
    if (t.includes('eng') || t.includes('dev') || t.includes('soft') || t.includes('code')) return 'engineering';
    if (t.includes('qual') || t.includes('qc') || t.includes('qa') || t.includes('test')) return 'quality';
    if (t.includes('fin') || t.includes('acct') || t.includes('treasury') || t.includes('budget')) return 'finance';
    if (t.includes('sec') || t.includes('trust') || t.includes('compliance')) return 'security';
    if (t.includes('art') || t.includes('creat') || t.includes('design') || t.includes('media') || t.includes('studio')) return 'art';
    if (t.includes('hard') || t.includes('lab') || t.includes('firm') || t.includes('iot') || t.includes('robot')) return 'hardware';
    if (t.includes('people') || t.includes('hr') || t.includes('talent') || t.includes('train')) return 'people';
    if (t.includes('ops') || t.includes('oper') || t.includes('it') || t.includes('infra')) return 'operations';
    if (t.includes('res') || t.includes('sci') || t.includes('intel')) return 'research';
    if (t.includes('exec') || t.includes('board') || t.includes('ceo')) return 'executive';
    if (t.includes('prod')) return 'product';
    if (t.includes('legal')) return 'legal';
    if (t.includes('supp') || t.includes('cust')) return 'support';
    if (t.includes('sale')) return 'sales';
    return 'executive';
  }

  function pointInPoly(px, py, pts) {
    let inside = false;
    for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
      const xi = pts[i][0], yi = pts[i][1];
      const xj = pts[j][0], yj = pts[j][1];
      const intersect = ((yi > py) !== (yj > py)) && (px < ((xj - xi) * (py - yi)) / ((yj - yi) || 1e-6) + xi);
      if (intersect) inside = !inside;
    }
    return inside;
  }

  function create3DWorld(opts) {
    const canvas = opts.canvas;
    const labelLayer = opts.labelLayer || null;
    if (!canvas) return null;
    const ctx = canvas.getContext('2d');

    const state = {
      active: false,
      plan: null,
      rooms: [],
      expansions: [],
      activityByRoom: new Map(),
      activityByWorker: new Map(),
      unmetByDept: new Map(),
      selectedRoomId: null,
      hoveredRoomId: null,
      hoveredWorkerId: null,
      hoveredCell: null,
      selectedWorkerId: null,
      activeSpeakerId: null,
      zoomedRoomId: null,
      showFurniture: true,
      showWorkers: true,
      showActivity: true,
      showGrid: true,
      showLabels: true,
      reducedMotion: false,
      architectMode: false,
      architectTool: 'inspect',
      lighting: 'cosmic', // 'cosmic' | 'dusk' | 'blueprint'
      autoOrbit: false,

      // Smooth damped 3D orbit camera
      cam: { yaw: 0.68, pitch: 0.62, dist: 21.5, tx: 0, ty: 0, tz: 0 },
      target: { yaw: 0.68, pitch: 0.62, dist: 21.5, tx: 0, ty: 0, tz: 0 },

      // Interaction state
      dragging: false,
      dragMode: 'orbit',
      dragMoved: false,
      lastX: 0,
      lastY: 0,
      keys: new Set(),

      // Hit test regions rebuilt each frame
      roomHits: [],
      workerHits: [],
      workerTags: [],
      workerBubbles: new Map(), // employee_id -> { text, expiresAt }
      cellHits: [],
      stars: [],

      rafId: null,
      time: 0,
      width: 900,
      height: 540,
      dpr: 1,
    };

    // Deterministic subtle background starfield (seeded, no Math.random flicker)
    for (let i = 0; i < 95; i++) {
      const s1 = Math.sin(i * 127.1 + 311.7) * 43758.5453;
      const s2 = Math.sin(i * 269.5 + 183.3) * 43758.5453;
      const s3 = Math.sin(i * 419.2 + 74.7) * 43758.5453;
      state.stars.push({
        u: s1 - Math.floor(s1),
        v: (s2 - Math.floor(s2)) * 0.62,
        r: 0.6 + (s3 - Math.floor(s3)) * 1.4,
        a: 0.2 + (s3 - Math.floor(s3)) * 0.55,
      });
    }

    const onSelectRoom = opts.onSelectRoom || function () {};
    const onSelectWorker = opts.onSelectWorker || function () {};
    const onArchitectCell = opts.onArchitectCell || function () {};
    const onHoverInfo = opts.onHoverInfo || function () {};

    // A single journey survives SSE and polling refreshes, including a mid-walk recall.
    const journeys = new Map();
    function updateJourneys(activity) {
      const {cols,rows} = gridCenter();
      const table = state.rooms.find(r => r.room_type === 'boardroom' && r.status === 'active');
      if (!table || state.architectMode) { journeys.clear(); return; }
      const attending = new Set();
      for (const session of activity.filter(s => s.kind === 'meeting')) {
        for (const id of session.participants) {
          const home = state.rooms.find(r => r.workers?.some(w => w.employee_id === id));
          if (!home || attending.has(id)) continue;
          const slot = attending.size;
          attending.add(id);
          const signature = [cols,rows,home.id,home.grid_x,home.grid_y,table.id,table.grid_x,table.grid_y,slot].join('/');
          let trip = journeys.get(id);
          if (trip?.signature !== signature) {
            trip = {
              signature,
              distance: 0,
              slot,
              seatFacing: global.FSCampus.seatFacing ? global.FSCampus.seatFacing(slot) : 'north',
              points: global.FSCampus.route(state.rooms, cols, rows, home, table, slot),
            };
            trip.total = trip.points.slice(1).reduce((sum, [x, z], i) =>
              sum + Math.hypot(x - trip.points[i][0], z - trip.points[i][1]), 0);
            journeys.set(id, trip);
          }
          trip.home = home.id;
          trip.table = table.id;
          trip.returning = false;
        }
      }
      for (const [id,trip] of journeys) if (!attending.has(id)) trip.returning = true;
    }
    function gridCenter() {
      if (state.plan) {
        return {
          cols: Math.max(4, state.plan.grid_cols || 8),
          rows: Math.max(4, state.plan.grid_rows || 6),
        };
      }
      const n = Math.max(4, state.expansions.length || 4);
      const cols = Math.min(6, Math.max(4, Math.ceil(Math.sqrt(n))));
      const rows = Math.max(4, Math.ceil(n / cols));
      return { cols, rows };
    }

    function cellToWorld(gx, gy, cols, rows) {
      return {
        x: (gx - cols / 2) * CELL_SIZE,
        z: (gy - rows / 2) * CELL_SIZE,
      };
    }

    function computeCameraBasis() {
      const { yaw, pitch, dist, tx, ty, tz } = state.cam;
      const cp = Math.cos(pitch);
      const sp = Math.sin(pitch);
      const cy = Math.cos(yaw);
      const sy = Math.sin(yaw);

      const cx = tx + dist * cp * sy;
      const cyPos = ty + dist * sp;
      const cz = tz + dist * cp * cy;

      // Forward unit vector (camera -> target)
      let fx = tx - cx, fy = ty - cyPos, fz = tz - cz;
      const flen = Math.hypot(fx, fy, fz) || 1;
      fx /= flen; fy /= flen; fz /= flen;

      // Right vector = normalize(cross(forward, worldUp(0,1,0)))
      let rx = -fz, ry = 0, rz = fx;
      const rlen = Math.hypot(rx, ry, rz) || 1;
      rx /= rlen; rz /= rlen;

      // Up vector = cross(right, forward)
      const ux = ry * fz - rz * fy;
      const uy = rz * fx - rx * fz;
      const uz = rx * fy - ry * fx;

      const fov = Math.min(state.width, state.height) * 0.96;
      return {
        pos: [cx, cyPos, cz],
        fwd: [fx, fy, fz],
        right: [rx, ry, rz],
        up: [ux, uy, uz],
        fov,
        halfW: state.width * 0.5 - (state.width > 900 && !document.getElementById('meeting-panel')?.hidden ? 195 : 0),
        halfH: state.height * 0.52,
      };
    }

    function project(wx, wy, wz, basis) {
      const dx = wx - basis.pos[0];
      const dy = wy - basis.pos[1];
      const dz = wz - basis.pos[2];
      const camZ = dx * basis.fwd[0] + dy * basis.fwd[1] + dz * basis.fwd[2];
      if (camZ < 0.35) return null;
      const camX = dx * basis.right[0] + dy * basis.right[1] + dz * basis.right[2];
      const camY = dx * basis.up[0] + dy * basis.up[1] + dz * basis.up[2];
      const scale = basis.fov / camZ;
      return {
        x: basis.halfW + camX * scale,
        y: basis.halfH - camY * scale,
        z: camZ,
        scale,
      };
    }

    function pushBox(polys, x0, y0, z0, x1, y1, z1, hexColor, optsBox) {
      const o = optsBox || {};
      const alpha = o.alpha !== undefined ? o.alpha : 1;
      const stroke = o.stroke || null;
      const strokeW = o.strokeW || 0.9;
      const theme = LIGHTING_THEMES[state.lighting] || LIGHTING_THEMES.cosmic;
      const ld = theme.lightDir;
      const lLen = Math.hypot(ld[0], ld[1], ld[2]) || 1;
      const lx = ld[0] / lLen, ly = ld[1] / lLen, lz = ld[2] / lLen;

      const faces = [
        // Top (+Y)
        { pts: [[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], n: [0, 1, 0], tint: o.topColor || hexColor },
        // Front (+Z)
        { pts: [[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], n: [0, 0, 1], tint: hexColor },
        // Back (-Z)
        { pts: [[x1, y0, z0], [x0, y0, z0], [x0, y1, z0], [x1, y1, z0]], n: [0, 0, -1], tint: hexColor },
        // Right (+X)
        { pts: [[x1, y0, z1], [x1, y0, z0], [x1, y1, z0], [x1, y1, z1]], n: [1, 0, 0], tint: hexColor },
        // Left (-X)
        { pts: [[x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0]], n: [-1, 0, 0], tint: hexColor },
      ];

      for (const f of faces) {
        if (o.skipBottom && f.n[1] < 0) continue;
        // Face center for back-face culling
        const cx = (f.pts[0][0] + f.pts[2][0]) * 0.5;
        const cy = (f.pts[0][1] + f.pts[2][1]) * 0.5;
        const cz = (f.pts[0][2] + f.pts[2][2]) * 0.5;
        const vx = o.basis.pos[0] - cx;
        const vy = o.basis.pos[1] - cy;
        const vz = o.basis.pos[2] - cz;
        if (vx * f.n[0] + vy * f.n[1] + vz * f.n[2] <= 0 && !o.doubleSided) continue;

        const proj = [];
        let zSum = 0;
        let ok = true;
        for (const p of f.pts) {
          const pr = project(p[0], p[1], p[2], o.basis);
          if (!pr) { ok = false; break; }
          proj.push([pr.x, pr.y]);
          zSum += pr.z;
        }
        if (!ok) continue;

        const ndl = Math.max(0, f.n[0] * lx + f.n[1] * ly + f.n[2] * lz);
        const shade = o.unlit ? 1 : (theme.ambient + ndl * (1.08 - theme.ambient));
        polys.push({
          pts: proj,
          depth: zSum * 0.25 + (o.depthBias || 0),
          fill: theme.wireframe ? shadeHex(f.tint, 0.45, Math.min(0.35, alpha)) : shadeHex(f.tint, shade, alpha),
          stroke: theme.wireframe ? shadeHex(o.wireColor || '#38bdf8', 1.1, 0.78) : stroke,
          strokeW: theme.wireframe ? 0.9 : strokeW,
          roomId: o.roomId || null,
          workerId: o.workerId || null,
        });
      }
    }

    function addRoomFurniture(polys, kind, x0, z0, x1, z1, yBase, pal, basis, t, optsFurn) {
      const o = optsFurn || {};
      const isZoomed = Boolean(o.isZoomed);
      const hasMeeting = Boolean(o.hasMeeting);
      const hasWork = Boolean(o.hasWork);
      const cx = (x0 + x1) * 0.5;
      const cz = (z0 + z1) * 0.5;
      const w = x1 - x0;
      const d = z1 - z0;
      const bx = (ax0, ay0, az0, ax1, ay1, az1, col, extra) =>
        pushBox(polys, ax0, yBase + ay0, az0, ax1, yBase + ay1, az1, col, Object.assign({ basis }, extra));

      const glowPulse = 0.82 + 0.18 * Math.sin(t * 2.8 + cx);
      const fastBlink = (Math.sin(t * 5.2 + cz * 3) > 0) ? 0.98 : 0.35;

      // Subtle architectural floor rug / center inlay
      bx(cx - w * 0.36, 0.002, cz - d * 0.32, cx + w * 0.36, 0.015, cz + d * 0.32, shadeHex(pal.floor, 1.28), {
        depthBias: 22, topColor: shadeHex(pal.floor, 1.38),
        stroke: shadeHex(pal.accent, 0.9, 0.25),
        strokeW: 0.7,
        skipBottom: true,
      });

      // Corner potted plant (planter + layered emerald foliage)
      const addPlant = (px, pz) => {
        bx(px - 0.10, 0, pz - 0.10, px + 0.10, 0.18, pz + 0.10, '#475569', { topColor: '#334155' });
        bx(px - 0.13, 0.18, pz - 0.13, px + 0.13, 0.36, pz + 0.13, '#10b981', { topColor: '#34d399' });
        bx(px - 0.08, 0.36, pz - 0.08, px + 0.08, 0.48, pz + 0.08, '#059669', { topColor: '#6ee7b7' });
      };

      // Ergonomic office chair (pedestal + seat + backrest) — also registers exact seat anchor
      const seats = [];
      const OPP_FACING = { north: 'south', south: 'north', east: 'west', west: 'east' };
      const addChair = (chx, chz, backSide, seatKind) => {
        seats.push({ x: chx, z: chz, facing: OPP_FACING[backSide] || 'north', kind: seatKind || 'desk' });
        bx(chx - 0.05, 0, chz - 0.05, chx + 0.05, 0.12, chz + 0.05, '#0f172a');
        bx(chx - 0.11, 0.12, chz - 0.11, chx + 0.11, 0.18, chz + 0.11, '#334155', { topColor: '#475569' });
        if (backSide === 'north') {
          bx(chx - 0.10, 0.18, chz - 0.11, chx + 0.10, 0.38, chz - 0.06, '#1e293b', { topColor: pal.accent });
        } else if (backSide === 'south') {
          bx(chx - 0.10, 0.18, chz + 0.06, chx + 0.10, 0.38, chz + 0.11, '#1e293b', { topColor: pal.accent });
        } else if (backSide === 'west') {
          bx(chx - 0.11, 0.18, chz - 0.10, chx - 0.06, 0.38, chz + 0.10, '#1e293b', { topColor: pal.accent });
        } else {
          bx(chx + 0.06, 0.18, chz - 0.10, chx + 0.11, 0.38, chz + 0.10, '#1e293b', { topColor: pal.accent });
        }
      };

      // Warm architectural floor lamp
      const addLamp = (lx, lz) => {
        bx(lx - 0.06, 0, lz - 0.06, lx + 0.06, 0.05, lz + 0.06, '#334155');
        bx(lx - 0.02, 0.05, lz - 0.02, lx + 0.02, 0.64, lz + 0.02, '#64748b');
        bx(lx - 0.09, 0.64, lz - 0.09, lx + 0.09, 0.78, lz + 0.09, '#fef08a', { topColor: '#ffffff', unlit: true, alpha: 0.9 });
      };

      // Live holographic Kanban / meeting board on back wall
      const addWallBoard = (bx0, bx1, bz) => {
        bx(bx0, 0.44, bz, bx1, 0.92, bz + 0.04, '#0f172a', { topColor: '#1e293b', stroke: pal.accent, strokeW: 0.9 });
        const span = bx1 - bx0;
        const barCol = hasWork ? '#34d399' : pal.accent;
        bx(bx0 + span * 0.08, 0.72, bz + 0.04, bx0 + span * 0.36, 0.84, bz + 0.055, barCol, { unlit: true, alpha: glowPulse });
        bx(bx0 + span * 0.42, 0.66, bz + 0.04, bx0 + span * 0.72, 0.84, bz + 0.055, '#38bdf8', { unlit: true, alpha: 0.85 });
        bx(bx0 + span * 0.10, 0.52, bz + 0.04, bx0 + span * 0.58, 0.62, bz + 0.055, '#fbbf24', { unlit: true, alpha: 0.8 });
      };

      if (kind === 'engineering' || kind === 'hardware') {
        // Dual workstation desks + chairs + glowing multi-monitors + keyboard pads
        bx(cx - w * 0.38, 0, cz - d * 0.28, cx + w * 0.08, 0.24, cz - d * 0.02, '#1e293b', { topColor: '#334155', stroke: 'rgba(148,163,184,0.28)' });
        // Monitor stands + dual ultra-wide code/waveform screens
        bx(cx - w * 0.32, 0.24, cz - d * 0.23, cx - w * 0.09, 0.50, cz - d * 0.17, '#0ea5e9', { topColor: '#38bdf8', unlit: true, alpha: glowPulse });
        bx(cx - w * 0.05, 0.24, cz - d * 0.23, cx + w * 0.06, 0.48, cz - d * 0.17, '#22d3ee', { topColor: '#67e8f9', unlit: true, alpha: 0.92 });
        // Keyboard & glowing work strip
        bx(cx - w * 0.26, 0.24, cz - d * 0.12, cx - w * 0.10, 0.26, cz - d * 0.06, '#0f172a', { topColor: hasWork ? '#34d399' : '#64748b', unlit: hasWork });
        addChair(cx - w * 0.18, cz + d * 0.12, 'south');
        // Tall server / hardware lab rack on right with animated blinking LEDs
        bx(cx + w * 0.18, 0, cz - d * 0.34, cx + w * 0.38, 0.92, cz - d * 0.08, '#0f172a', { topColor: '#1e293b', stroke: pal.accent });
        bx(cx + w * 0.20, 0.68, cz - d * 0.08, cx + w * 0.36, 0.74, cz - d * 0.06, pal.accent, { unlit: true, alpha: glowPulse });
        bx(cx + w * 0.20, 0.50, cz - d * 0.08, cx + w * 0.36, 0.56, cz - d * 0.06, '#34d399', { unlit: true, alpha: fastBlink });
        bx(cx + w * 0.20, 0.32, cz - d * 0.08, cx + w * 0.36, 0.38, cz - d * 0.06, kind === 'hardware' ? '#fbbf24' : '#38bdf8', { unlit: true, alpha: 0.9 });
        if (kind === 'hardware') {
          // Hardware oscilloscope + ESP32 prototype bench in foreground
          bx(cx + w * 0.14, 0, cz + d * 0.10, cx + w * 0.38, 0.26, cz + d * 0.32, '#132f3a', { topColor: '#1e4552', stroke: '#22d3ee' });
          bx(cx + w * 0.18, 0.26, cz + d * 0.14, cx + w * 0.30, 0.44, cz + d * 0.22, '#10b981', { unlit: true, alpha: glowPulse });
        } else {
          addPlant(x0 + 0.22, z1 - 0.22);
        }
        addWallBoard(cx - w * 0.32, cx + w * 0.10, z0 + 0.06);
      } else if (kind === 'executive' || kind === 'product' || kind === 'legal') {
        // Sculpted glass conference table + holographic centerpiece + 4 ergonomic chairs
        bx(cx - w * 0.28, 0, cz - d * 0.17, cx + w * 0.28, 0.26, cz + d * 0.17, '#1e293b', { topColor: '#2d3d5c', stroke: 'rgba(147,197,253,0.42)' });
        bx(cx - w * 0.18, 0.26, cz - d * 0.08, cx + w * 0.18, 0.30, cz + d * 0.08, pal.accent, { unlit: true, alpha: hasMeeting ? 0.95 : 0.7 });
        // Floating tabletop hologram cube/projector when active or zoomed
        if (hasMeeting || isZoomed) {
          const holoH = 0.44 + Math.sin(t * 2.5) * 0.04;
          bx(cx - 0.11, holoH, cz - 0.11, cx + 0.11, holoH + 0.20, cz + 0.11, '#38bdf8', { unlit: true, alpha: 0.48, stroke: '#bae6fd', strokeW: 1.0 });
        }
        addChair(cx - w * 0.16, cz + d * 0.28, 'south', 'conference');
        addChair(cx + w * 0.16, cz + d * 0.28, 'south', 'conference');
        addChair(cx - w * 0.16, cz - d * 0.28, 'north', 'conference');
        addChair(cx + w * 0.16, cz - d * 0.28, 'north', 'conference');
        if (w > d * 1.35) {
          addChair(cx - w * 0.36, cz, 'west', 'conference');
          addChair(cx + w * 0.36, cz, 'east', 'conference');
        }
        addPlant(x0 + 0.20, z0 + 0.22);
        addLamp(x1 - 0.20, z0 + 0.22);
        addWallBoard(cx - w * 0.24, cx + w * 0.24, z0 + 0.06);
      } else if (kind === 'marketing' || kind === 'sales') {
        // Presentation stage + illuminated podium + live campaign metrics screen
        bx(cx - w * 0.34, 0, cz - d * 0.32, cx + w * 0.34, 0.14, cz + d * 0.04, '#241a3d', { topColor: '#352459', stroke: pal.accent });
        bx(cx - w * 0.09, 0.14, cz - d * 0.12, cx + w * 0.09, 0.56, cz + d * 0.01, '#4c1d95', { topColor: pal.accent });
        bx(cx - w * 0.30, 0.18, cz - d * 0.30, cx + w * 0.30, 0.90, cz - d * 0.25, '#1e1b4b', { stroke: pal.accent });
        bx(cx - w * 0.24, 0.26, cz - d * 0.25, cx - w * 0.12, 0.62, cz - d * 0.23, '#c084fc', { unlit: true, alpha: glowPulse });
        bx(cx - w * 0.06, 0.26, cz - d * 0.25, cx + w * 0.06, 0.78, cz - d * 0.23, '#38bdf8', { unlit: true, alpha: 0.9 });
        bx(cx + w * 0.12, 0.26, cz - d * 0.25, cx + w * 0.24, 0.70, cz - d * 0.23, '#34d399', { unlit: true, alpha: 0.9 });
        addChair(cx - w * 0.18, cz + d * 0.24, 'south');
        addChair(cx + w * 0.18, cz + d * 0.24, 'south');
        addPlant(x1 - 0.20, z1 - 0.20);
      } else if (kind === 'operations' || kind === 'security') {
        // Twin NOC server racks + live blinking telemetry + curved ops console
        bx(cx - w * 0.36, 0, cz - d * 0.32, cx - w * 0.18, 0.92, cz - d * 0.10, '#0f172a', { topColor: '#1e293b', stroke: pal.accent });
        bx(cx - w * 0.12, 0, cz - d * 0.32, cx + w * 0.06, 0.92, cz - d * 0.10, '#0f172a', { topColor: '#1e293b', stroke: pal.accent });
        bx(cx - w * 0.34, 0.66, cz - d * 0.10, cx - w * 0.20, 0.73, cz - d * 0.08, pal.accent, { unlit: true, alpha: glowPulse });
        bx(cx - w * 0.34, 0.44, cz - d * 0.10, cx - w * 0.20, 0.51, cz - d * 0.08, '#34d399', { unlit: true, alpha: fastBlink });
        bx(cx - w * 0.10, 0.56, cz - d * 0.10, cx + w * 0.04, 0.63, cz - d * 0.08, '#38bdf8', { unlit: true, alpha: glowPulse });
        bx(cx + w * 0.10, 0, cz - d * 0.06, cx + w * 0.36, 0.26, cz + d * 0.24, '#1e293b', { topColor: '#334155', stroke: 'rgba(148,163,184,0.3)' });
        bx(cx + w * 0.14, 0.26, cz + d * 0.01, cx + w * 0.32, 0.54, cz + d * 0.07, pal.accent, { unlit: true, alpha: 0.92 });
        addChair(cx - w * 0.04, cz + d * 0.16, 'west');
      } else if (kind === 'quality') {
        // QC Inspection test bench + glowing emerald verification arch + diagnostic screen
        bx(cx - w * 0.30, 0, cz - d * 0.16, cx + w * 0.30, 0.28, cz + d * 0.16, '#132a27', { topColor: '#1c403a', stroke: '#34d399' });
        bx(cx - w * 0.24, 0.28, cz - d * 0.04, cx - w * 0.18, 0.78, cz + d * 0.04, '#1e293b');
        bx(cx + w * 0.18, 0.28, cz - d * 0.04, cx + w * 0.24, 0.78, cz + d * 0.04, '#1e293b');
        bx(cx - w * 0.24, 0.72, cz - d * 0.04, cx + w * 0.24, 0.80, cz + d * 0.04, '#34d399', { unlit: true, alpha: glowPulse });
        addChair(cx, cz + d * 0.28, 'south');
        addWallBoard(cx - w * 0.28, cx + w * 0.28, z0 + 0.06);
        addPlant(x0 + 0.20, z1 - 0.20);
      } else if (kind === 'art') {
        // Creative studio drafting table + luminous art display + studio key light
        bx(cx - w * 0.32, 0, cz - d * 0.14, cx + w * 0.06, 0.28, cz + d * 0.18, '#2e1a36', { topColor: '#4a2559', stroke: pal.accent });
        bx(cx + w * 0.12, 0, cz - d * 0.24, cx + w * 0.34, 0.80, cz - d * 0.14, '#f472b6', { topColor: '#fbcfe8', unlit: true, alpha: 0.9 });
        addLamp(cx - w * 0.28, cz - d * 0.28);
        addChair(cx - w * 0.12, cz + d * 0.28, 'south');
        addPlant(x1 - 0.20, z1 - 0.20);
      } else if (kind === 'finance') {
        // Financial command desk + triple amber/emerald/cyan ledger displays
        bx(cx - w * 0.32, 0, cz - d * 0.16, cx + w * 0.32, 0.26, cz + d * 0.14, '#241e12', { topColor: '#3b301b', stroke: '#fbbf24' });
        bx(cx - w * 0.26, 0.26, cz - d * 0.10, cx - w * 0.11, 0.56, cz - d * 0.04, '#fbbf24', { unlit: true, alpha: glowPulse });
        bx(cx - w * 0.07, 0.26, cz - d * 0.10, cx + w * 0.07, 0.60, cz - d * 0.04, '#34d399', { unlit: true, alpha: 0.94 });
        bx(cx + w * 0.11, 0.26, cz - d * 0.10, cx + w * 0.26, 0.56, cz - d * 0.04, '#38bdf8', { unlit: true, alpha: 0.9 });
        addChair(cx - w * 0.14, cz + d * 0.28, 'south');
        addChair(cx + w * 0.14, cz + d * 0.28, 'south');
        addLamp(x0 + 0.20, z0 + 0.22);
      } else if (kind === 'people' || kind === 'support') {
        // Recruiting & People lounge: warm interview table, armchairs, Talent Board & greenery
        bx(cx - w * 0.30, 0, cz - d * 0.22, cx + w * 0.08, 0.28, cz - d * 0.04, '#1e3a38', { topColor: '#2dd4bf', stroke: 'rgba(153,246,228,0.42)' });
        addChair(cx - w * 0.20, cz + d * 0.16, 'south');
        addChair(cx + w * 0.02, cz + d * 0.16, 'south');
        bx(cx + w * 0.18, 0, cz - d * 0.28, cx + w * 0.36, 0.84, cz + d * 0.06, '#132623', { topColor: '#23423d', stroke: pal.accent });
        addWallBoard(cx - w * 0.30, cx + w * 0.12, z0 + 0.06);
        addPlant(x0 + 0.20, z1 - 0.20);
      } else {
        // Research / general studio desk + whiteboard + chair + lamp
        bx(cx - w * 0.28, 0, cz - d * 0.08, cx + w * 0.28, 0.24, cz + d * 0.18, '#1e293b', { topColor: '#334155', stroke: 'rgba(148,163,184,0.3)' });
        addWallBoard(cx - w * 0.28, cx + w * 0.28, z0 + 0.06);
        addChair(cx, cz + d * 0.30, 'south');
        addPlant(x0 + 0.20, z0 + 0.22);
      }

      // Low bookcase with colored binders, a clock and a potted succulent.
      if (isZoomed || kind === 'executive' || kind === 'research') {
        const sx = x0 + .04, sz = cz - .17;
        bx(sx,0,sz,sx+.20,.46,sz+.54,'#26344b',{topColor:'#79899e'});
        for (let i=0; i<5; i++) {
          const z = sz+.04+i*.095;
          bx(sx+.19,.10,z,sx+.22,.34+(i%2)*.04,z+.075,[pal.accent,'#fbbf24','#e2e8f0'][i%3]);
        }
        bx(sx+.03,.46,sz+.04,sx+.16,.61,sz+.16,'#e2e8f0');
        bx(sx+.04,.61,sz+.05,sx+.15,.69,sz+.15,'#34d399');
        bx(sx+.03,.46,sz+.31,sx+.16,.65,sz+.49,'#0f172a',{topColor:pal.accent});
        bx(sx+.16,.51,sz+.34,sx+.17,.6,sz+.46,'#bae6fd',{unlit:true});
      }
      // Live holographic meeting floor ring when room has active meetings / cross-dept sessions
      if (hasMeeting) {
        bx(cx - w * 0.26, 0.018, cz - d * 0.24, cx + w * 0.26, 0.032, cz + d * 0.24, '#a78bfa', {
          unlit: true,
          alpha: 0.26 + 0.12 * Math.sin(t * 3.2),
          depthBias: 18, stroke: '#c4b5fd',
          strokeW: 1.2,
          skipBottom: true,
        });
      }
      return seats;
    }

    function add3DWorker(polys, worker, wx, wy, wz, basis, activeKind, t, optsW) {
      const ow = optsW || {};
      const isSeated = Boolean(ow.seated && !ow.isMoving);
      const facing = ow.facing || 'north';
      const dirMap = {
        north: { fx: 0, fz: -1, rx: 1, rz: 0 },
        south: { fx: 0, fz: 1, rx: -1, rz: 0 },
        east:  { fx: 1, fz: 0, rx: 0, rz: 1 },
        west:  { fx: -1, fz: 0, rx: 0, rz: -1 },
      };
      const dir = dirMap[facing] || dirMap.north;
      const hasSprite = !!(worker.sprite && worker.sprite.palette);
      const pal = hasSprite ? (SPRITE_COLORS[worker.sprite.palette] || SPRITE_COLORS.cosmic) : null;
      const bodyType = (worker.sprite && worker.sprite.body) || 'round';
      const acc = (worker.sprite && worker.sprite.accessories) || {};
      const isHovered = state.hoveredWorkerId === worker.employee_id;
      const isSelected = state.selectedWorkerId === worker.employee_id;
      const phase = t * 3.8 + wx * 2.7 + wz * 1.9;
      const idleBreath = state.reducedMotion ? 0 : Math.sin(phase * 0.55) * (isSeated ? 0.010 : 0.016);
      const bob = (activeKind && !state.reducedMotion) ? Math.sin(phase) * (isSeated ? 0.018 : 0.035) : idleBreath;
      const armSwing = state.reducedMotion ? 0 : (activeKind ? Math.sin(phase * 2.4) * 0.045 : Math.sin(phase * 0.65) * 0.018);
      const legStride = (ow.isMoving && !state.reducedMotion) ? Math.sin(phase * 2.1) * 0.055 : 0;
      const seatDrop = isSeated ? -0.07 : 0;

      // Ground contact shadow + luminous selection/hover/activity ring
      pushBox(polys, wx - 0.18, wy + 0.004, wz - 0.16, wx + 0.18, wy + 0.016, wz + 0.16, '#020617', {
        basis, unlit: true, alpha: 0.48, skipBottom: true, workerId: worker.employee_id,
      });
      if (activeKind || isHovered || isSelected) {
        const ringCol = isSelected
          ? '#ffffff'
          : activeKind === 'review'
          ? '#34d399'
          : activeKind === 'meeting' || activeKind === 'cross_department'
          ? '#c084fc'
          : '#38bdf8';
        pushBox(polys, wx - 0.27, wy + 0.01, wz - 0.27, wx + 0.27, wy + 0.032, wz + 0.27, ringCol, {
          basis, unlit: true, alpha: isSelected ? 0.85 : isHovered ? 0.72 : 0.44, workerId: worker.employee_id,
        });
      }

      const customImgMeta = worker.sprite && worker.sprite.custom_image && worker.sprite.custom_image.url
        ? worker.sprite.custom_image
        : null;
      const customImgEntry = customImgMeta && global.FSWorldSprites && global.FSWorldSprites.getCustomSpriteEntry
        ? global.FSWorldSprites.getCustomSpriteEntry(customImgMeta)
        : null;
      const hasLoadedCustomImg = Boolean(customImgEntry && customImgEntry.loaded && customImgEntry.img);

      if (hasLoadedCustomImg) {
        // Crisp 2.5D upright custom sprite standee depth-sorted right inside the 3D office
        const footProj = project(wx, wy + 0.02 + seatDrop + bob, wz, basis);
        const topSpriteProj = project(wx, wy + 0.88 + seatDrop + bob, wz, basis);
        if (footProj && topSpriteProj) {
          const im = customImgEntry.img;
          const standeeH = Math.max(22, Math.min(130, Math.abs(footProj.y - topSpriteProj.y)));
          const aspect = (im.naturalWidth && im.naturalHeight) ? (im.naturalWidth / im.naturalHeight) : 1;
          const standeeW = Math.max(18, Math.min(standeeH * 1.4, standeeH * aspect));
          polys.push({
            customSprite: {
              img: im,
              x: footProj.x - standeeW * 0.5,
              y: footProj.y - standeeH,
              w: standeeW,
              h: standeeH,
              isSelected,
              isHovered,
              accent: pal ? pal.accent : '#60a5fa',
            },
            depth: (footProj.z + topSpriteProj.z) * 0.5 - 0.06,
            workerId: worker.employee_id,
          });
        }
      } else if (!hasSprite) {
        // Honest neutral wireframe placeholder silhouette when no sprite is set
        pushBox(polys, wx - 0.14, wy + 0.08 + seatDrop + bob, wz - 0.11, wx + 0.14, wy + 0.48 + seatDrop + bob, wz + 0.11, '#64748b', {
          basis, alpha: 0.45, stroke: isSelected ? '#ffffff' : '#cbd5e1', strokeW: 1.0, workerId: worker.employee_id,
        });
        pushBox(polys, wx - 0.11, wy + 0.50 + seatDrop + bob, wz - 0.11, wx + 0.11, wy + 0.72 + seatDrop + bob, wz + 0.11, '#94a3b8', {
          basis, alpha: 0.52, stroke: isSelected ? '#ffffff' : '#e2e8f0', strokeW: 1.0, workerId: worker.employee_id,
        });
      } else {
        if (isSeated) {
          // Seated articulated legs: horizontal thighs projecting forward toward desk/table + vertical shins tucked underneath
          const kneeX = wx + dir.fx * 0.15;
          const kneeZ = wz + dir.fz * 0.15;
          const thX0 = Math.min(wx, kneeX) - (dir.fx === 0 ? 0.11 : 0.04);
          const thX1 = Math.max(wx, kneeX) + (dir.fx === 0 ? 0.11 : 0.04);
          const thZ0 = Math.min(wz, kneeZ) - (dir.fz === 0 ? 0.11 : 0.04);
          const thZ1 = Math.max(wz, kneeZ) + (dir.fz === 0 ? 0.11 : 0.04);
          pushBox(polys, thX0, wy + 0.16, thZ0, thX1, wy + 0.24, thZ1, '#0f172a', {
            basis, topColor: '#1e293b', workerId: worker.employee_id,
          });
          // Lower shins dropping vertically from knees to floor under desk/table
          pushBox(polys, kneeX - 0.09, wy + 0.02, kneeZ - 0.06, kneeX + 0.09, wy + 0.18, kneeZ + 0.06, '#0f172a', {
            basis, topColor: '#1e293b', workerId: worker.employee_id,
          });
        } else {
          // Upright walking / standing articulated twin legs
          pushBox(polys, wx - 0.11, wy + 0.02, wz - 0.06 + legStride, wx - 0.02, wy + 0.25, wz + 0.06 + legStride, '#0f172a', {
            basis, topColor: '#1e293b', workerId: worker.employee_id,
          });
          pushBox(polys, wx + 0.02, wy + 0.02, wz - 0.06 - legStride, wx + 0.11, wy + 0.25, wz + 0.06 - legStride, '#0f172a', {
            basis, topColor: '#1e293b', workerId: worker.employee_id,
          });
        }

        const torsoY0 = wy + 0.25 + seatDrop + bob;
        const torsoY1 = wy + 0.58 + seatDrop + bob;
        // Torso sculpted by sprite body style (tailored / labcoat / hoodie / smock / square / round)
        const torsoW = bodyType === 'square' ? 0.18 : bodyType === 'tailored' ? 0.165 : 0.155;
        const torsoCol = bodyType === 'labcoat' ? '#e2e8f0' : pal.outfit;
        const torsoTop = bodyType === 'labcoat' ? '#ffffff' : pal.accent;
        pushBox(polys, wx - torsoW, torsoY0, wz - 0.11, wx + torsoW, torsoY1, wz + 0.11, torsoCol, {
          basis,
          topColor: torsoTop,
          stroke: isSelected ? '#ffffff' : isHovered ? '#bae6fd' : 'rgba(255,255,255,0.2)',
          strokeW: isSelected ? 1.4 : 0.9,
          workerId: worker.employee_id,
        });

        // Inner lapel/tie or hoodie accent oriented along facing side
        const frontOffX = dir.fx * 0.115;
        const frontOffZ = dir.fz * 0.115;
        if (bodyType === 'tailored' || bodyType === 'labcoat') {
          pushBox(polys, wx + frontOffX - 0.04, torsoY0 + 0.09, wz + frontOffZ - 0.04, wx + frontOffX + 0.04, torsoY1 - 0.02, wz + frontOffZ + 0.04, pal.accent, {
            basis, unlit: false, workerId: worker.employee_id,
          });
        } else if (bodyType === 'varsity') {
          pushBox(polys, wx - 0.16, torsoY0 + 0.03, wz - 0.115, wx + 0.16, torsoY0 + 0.07, wz + 0.115, pal.accent, { basis, workerId: worker.employee_id });
        } else if (bodyType === 'hoodie') {
          pushBox(polys, wx - 0.12, torsoY1 - 0.05, wz - 0.125, wx + 0.12, torsoY1 + 0.03, wz - 0.04, shadeHex(pal.outfit, 0.82), {
            basis, workerId: worker.employee_id,
          });
        }

        // Articulated Left & Right Arms: angled forward toward desk/table when seated, swinging when walking
        if (isSeated) {
          const reachX = dir.fx * 0.16;
          const reachZ = dir.fz * 0.16;
          const sideX = dir.rx * (torsoW + 0.03);
          const sideZ = dir.rz * (torsoW + 0.03);
          const lArmX = wx - sideX + reachX * 0.5;
          const lArmZ = wz - sideZ + reachZ * 0.5;
          const rArmX = wx + sideX + reachX * 0.5;
          const rArmZ = wz + sideZ + reachZ * 0.5;
          const spanX = Math.abs(dir.fx) ? 0.12 : 0.05;
          const spanZ = Math.abs(dir.fz) ? 0.12 : 0.05;
          pushBox(polys, lArmX - spanX, torsoY0 + 0.08 + armSwing * 0.6, lArmZ - spanZ, lArmX + spanX, torsoY0 + 0.20 + armSwing * 0.6, lArmZ + spanZ, torsoCol, {
            basis, topColor: pal.accent, workerId: worker.employee_id,
          });
          pushBox(polys, rArmX - spanX, torsoY0 + 0.08 - armSwing * 0.6, rArmZ - spanZ, rArmX + spanX, torsoY0 + 0.20 - armSwing * 0.6, rArmZ + spanZ, torsoCol, {
            basis, topColor: pal.accent, workerId: worker.employee_id,
          });
        } else {
          pushBox(polys, wx - torsoW - 0.075, torsoY0 + 0.05 + armSwing, wz - 0.06, wx - torsoW - 0.005, torsoY1 - 0.03 + armSwing * 0.4, wz + 0.06, torsoCol, {
            basis, topColor: pal.accent, workerId: worker.employee_id,
          });
          pushBox(polys, wx + torsoW + 0.005, torsoY0 + 0.05 - armSwing, wz - 0.06, wx + torsoW + 0.075, torsoY1 - 0.03 - armSwing * 0.4, wz + 0.06, torsoCol, {
            basis, topColor: pal.accent, workerId: worker.employee_id,
          });
        }

        // Glowing badge pin if equipped
        if (acc.badge) {
          const badgeCol = acc.badge === 'qc-shield' ? '#34d399' : acc.badge === 'executive' ? '#fbbf24' : '#38bdf8';
          pushBox(polys, wx + 0.05, torsoY0 + 0.19, wz + 0.11, wx + 0.12, torsoY0 + 0.26, wz + 0.135, badgeCol, {
            basis, unlit: true, workerId: worker.employee_id,
          });
        }

        const headY0 = torsoY1 + 0.01;
        // Expressive 3D Head + Sculpted Hair Crown
        pushBox(polys, wx - 0.115, headY0, wz - 0.11, wx + 0.115, headY0 + 0.22, wz + 0.11, pal.skin, {
          basis, topColor: pal.hair, stroke: isSelected ? '#ffffff' : null, workerId: worker.employee_id,
        });
        pushBox(polys, wx - 0.122, headY0 + 0.17, wz - 0.118, wx + 0.122, headY0 + 0.25, wz + 0.10, pal.hair, {
          basis, topColor: shadeHex(pal.hair, 1.25), workerId: worker.employee_id,
        });

        // 3D Eyewear Accessories oriented along facing side
        const eyeX = wx + dir.fx * 0.11;
        const eyeZ = wz + dir.fz * 0.11;
        if (acc.eyewear === 'visor') {
          const vwX = dir.fx === 0 ? 0.125 : 0.025;
          const vwZ = dir.fz === 0 ? 0.125 : 0.025;
          pushBox(polys, eyeX - vwX, headY0 + 0.08, eyeZ - vwZ, eyeX + vwX, headY0 + 0.15, eyeZ + vwZ, '#22d3ee', {
            basis, unlit: true, alpha: 0.94, workerId: worker.employee_id,
          });
        } else if (acc.eyewear === 'glasses' || acc.eyewear === 'safety-goggles') {
          const gCol = acc.eyewear === 'safety-goggles' ? '#34d399' : '#e2e8f0';
          const vwX = dir.fx === 0 ? 0.10 : 0.02;
          const vwZ = dir.fz === 0 ? 0.10 : 0.02;
          pushBox(polys, eyeX - vwX, headY0 + 0.08, eyeZ - vwZ, eyeX + vwX, headY0 + 0.14, eyeZ + vwZ, gCol, {
            basis, unlit: true, alpha: 0.85, workerId: worker.employee_id,
          });
        } else if (acc.eyewear === 'monocle') {
          pushBox(polys, eyeX + 0.02, headY0 + 0.08, eyeZ - 0.02, eyeX + 0.09, headY0 + 0.14, eyeZ + 0.04, '#fbbf24', {
            basis, unlit: true, workerId: worker.employee_id,
          });
        }

        // 3D Headwear Accessories
        if (acc.headwear === 'headset') {
          pushBox(polys, wx - 0.145, headY0 + 0.06, wz - 0.04, wx - 0.112, headY0 + 0.17, wz + 0.04, '#38bdf8', {
            basis, unlit: true, workerId: worker.employee_id,
          });
          pushBox(polys, wx + 0.112, headY0 + 0.06, wz - 0.04, wx + 0.145, headY0 + 0.17, wz + 0.04, '#38bdf8', {
            basis, unlit: true, workerId: worker.employee_id,
          });
          pushBox(polys, wx - 0.13, headY0 + 0.24, wz - 0.025, wx + 0.13, headY0 + 0.28, wz + 0.025, '#0ea5e9', {
            basis, workerId: worker.employee_id,
          });
        } else if (acc.headwear === 'fedora') {
          pushBox(polys, wx - 0.19, headY0 + 0.22, wz - 0.17, wx + 0.19, headY0 + 0.25, wz + 0.17, pal.accent, { basis, workerId: worker.employee_id });
          pushBox(polys, wx - 0.12, headY0 + 0.25, wz - 0.11, wx + 0.12, headY0 + 0.36, wz + 0.11, pal.hair, { basis, workerId: worker.employee_id });
        } else if (acc.headwear === 'beret') {
          pushBox(polys, wx - 0.14, headY0 + 0.23, wz - 0.12, wx + 0.15, headY0 + 0.31, wz + 0.10, '#f472b6', {
            basis, topColor: '#fbcfe8', workerId: worker.employee_id,
          });
        } else if (acc.headwear === 'hardhat') {
          pushBox(polys, wx - 0.14, headY0 + 0.22, wz - 0.14, wx + 0.14, headY0 + 0.33, wz + 0.14, '#facc15', {
            basis, topColor: '#fef08a', workerId: worker.employee_id,
          });
        } else if (acc.headwear === 'cap' || acc.headwear === 'beanie') {
          const capCol = acc.headwear === 'beanie' ? pal.accent : '#1e293b';
          pushBox(polys, wx - 0.13, headY0 + 0.22, wz - 0.12, wx + 0.13, headY0 + 0.31, wz + 0.15, capCol, {
            basis, topColor: pal.accent, workerId: worker.employee_id,
          });
        }
      }

      const headProj = project(wx, wy + 0.56 + seatDrop + bob, wz, basis);
      if (headProj) {
        state.workerHits.push({
          worker,
          wx,
          wy,
          wz,
          x: headProj.x,
          y: headProj.y,
          r: Math.max(14, Math.min(36, headProj.scale * 0.42)),
          depth: headProj.z,
          activeKind,
        });
      }
      const topProj = project(wx, wy + 1.00 + seatDrop + bob, wz, basis);
      if (topProj) {
        state.workerTags.push({
          worker,
          x: topProj.x,
          y: topProj.y,
          depth: topProj.z,
          activeKind,
          isHovered,
          isSelected,
          isZoomedRoom: Boolean(ow.isZoomedRoom),
        });
      }
    }

    function renderFrame(dt) {
      if (!state.active) return;
      state.time += dt;
      for (const [id,trip] of journeys) {
        const step = state.reducedMotion ? trip.total : dt * Math.max(2.8,trip.total/3.5);
        trip.distance = Math.max(0,Math.min(trip.total,trip.distance + (trip.returning ? -step : step)));
        if (trip.returning && !trip.distance) journeys.delete(id);
      }

      // Smooth keyboard movement
      if (state.keys.size) {
        const panSpeed = dt * 9.5;
        const rotSpeed = dt * 1.45;
        const sy = Math.sin(state.target.yaw);
        const cy = Math.cos(state.target.yaw);
        if (state.keys.has('w') || state.keys.has('arrowup')) {
          state.target.tx -= sy * panSpeed;
          state.target.tz -= cy * panSpeed;
        }
        if (state.keys.has('s') || state.keys.has('arrowdown')) {
          state.target.tx += sy * panSpeed;
          state.target.tz += cy * panSpeed;
        }
        if (state.keys.has('a') || state.keys.has('arrowleft')) {
          state.target.tx -= cy * panSpeed;
          state.target.tz += sy * panSpeed;
        }
        if (state.keys.has('d') || state.keys.has('arrowright')) {
          state.target.tx += cy * panSpeed;
          state.target.tz -= sy * panSpeed;
        }
        if (state.keys.has('q')) state.target.yaw -= rotSpeed;
        if (state.keys.has('e')) state.target.yaw += rotSpeed;
      }

      if (state.autoOrbit && !state.dragging && !state.reducedMotion) {
        state.target.yaw += dt * 0.16;
      }

      // Exponential camera smoothing
      const damp = Math.min(1, dt * 8.5);
      for (const k of ['yaw', 'pitch', 'dist', 'tx', 'ty', 'tz']) {
        state.cam[k] += (state.target[k] - state.cam[k]) * damp;
      }

      const theme = LIGHTING_THEMES[state.lighting] || LIGHTING_THEMES.cosmic;
      const w = state.width;
      const h = state.height;

      // Sky gradient
      const bgGrad = ctx.createLinearGradient(0, 0, 0, h);
      bgGrad.addColorStop(0, theme.skyTop);
      bgGrad.addColorStop(1, theme.skyBot);
      ctx.fillStyle = bgGrad;
      ctx.fillRect(0, 0, w, h);

      // Subtle atmospheric glow behind campus
      const rad = ctx.createRadialGradient(w * 0.5, h * 0.45, 20, w * 0.5, h * 0.48, Math.max(w, h) * 0.58);
      rad.addColorStop(0, state.lighting === 'dusk' ? 'rgba(251,191,36,0.10)' : 'rgba(59,130,246,0.07)');
      rad.addColorStop(0.6, 'rgba(59,130,246,0.03)');
      rad.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = rad;
      ctx.fillRect(0, 0, w, h);

      // Stars
      if (theme.stars) {
        for (const st of state.stars) {
          const twinkle = state.reducedMotion ? 1 : (0.75 + 0.25 * Math.sin(state.time * 1.4 + st.u * 20));
          ctx.fillStyle = `rgba(226, 238, 255, ${(st.a * twinkle).toFixed(2)})`;
          ctx.beginPath();
          ctx.arc(st.u * w, st.v * h, st.r, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      const basis = computeCameraBasis();
      const { cols, rows } = gridCenter();
      const halfWWorld = (cols * CELL_SIZE) * 0.5 + 0.9;
      const halfDWorld = (rows * CELL_SIZE) * 0.5 + 0.9;

      const polys = [];
      state.roomHits = [];
      state.workerHits = [];
      state.workerTags = [];
      state.cellHits = [];

      // 1. Architectural Campus Podium Slab
      pushBox(polys, -halfWWorld, -0.42, -halfDWorld, halfWWorld, 0, halfDWorld, theme.podiumSide, {
        basis,
        topColor: theme.podiumTop,
        stroke: 'rgba(96, 165, 250, 0.26)',
        strokeW: 1.1,
        depthBias: 100, // Always behind rooms sitting on top
      });

      // Draw podium base first so grid lines & shadows sit cleanly atop y=0
      polys.sort((a, b) => b.depth - a.depth);
      for (const p of polys) {
        ctx.beginPath();
        ctx.moveTo(p.pts[0][0], p.pts[0][1]);
        for (let i = 1; i < p.pts.length; i++) ctx.lineTo(p.pts[i][0], p.pts[i][1]);
        ctx.closePath();
        ctx.fillStyle = p.fill;
        ctx.fill();
        if (p.stroke) {
          ctx.strokeStyle = p.stroke;
          ctx.lineWidth = p.strokeW;
          ctx.stroke();
        }
      }
      polys.length = 0;

      // 2. Campus Grid Lines & Empty Architect Cell Hit Targets
      const occupied = new Set();
      state.rooms.forEach(r => {
        for (let x = r.grid_x; x < r.grid_x + (r.width || 1); x++) {
          for (let y = r.grid_y; y < r.grid_y + (r.height || 1); y++) {
            occupied.add(`${x},${y}`);
          }
        }
      });

      if (state.showGrid || state.architectMode) {
        ctx.strokeStyle = theme.gridStroke;
        ctx.lineWidth = 1;
        for (let gx = 0; gx <= cols; gx++) {
          const x = (gx - cols / 2) * CELL_SIZE;
          const p0 = project(x, 0.01, -rows * CELL_SIZE * 0.5, basis);
          const p1 = project(x, 0.01, rows * CELL_SIZE * 0.5, basis);
          if (p0 && p1) {
            ctx.beginPath(); ctx.moveTo(p0.x, p0.y); ctx.lineTo(p1.x, p1.y); ctx.stroke();
          }
        }
        for (let gy = 0; gy <= rows; gy++) {
          const z = (gy - rows / 2) * CELL_SIZE;
          const p0 = project(-cols * CELL_SIZE * 0.5, 0.01, z, basis);
          const p1 = project(cols * CELL_SIZE * 0.5, 0.01, z, basis);
          if (p0 && p1) {
            ctx.beginPath(); ctx.moveTo(p0.x, p0.y); ctx.lineTo(p1.x, p1.y); ctx.stroke();
          }
        }
      }

      // Highlight interactive 3D empty cells when Architect Mode is active
      if (state.architectMode && state.architectTool !== 'inspect') {
        for (let gx = 0; gx < cols; gx++) {
          for (let gy = 0; gy < rows; gy++) {
            if (occupied.has(`${gx},${gy}`)) continue;
            const c0 = cellToWorld(gx, gy, cols, rows);
            const c1 = cellToWorld(gx + 1, gy + 1, cols, rows);
            const q = [
              project(c0.x + 0.1, 0.03, c0.z + 0.1, basis),
              project(c1.x - 0.1, 0.03, c0.z + 0.1, basis),
              project(c1.x - 0.1, 0.03, c1.z - 0.1, basis),
              project(c0.x + 0.1, 0.03, c1.z - 0.1, basis),
            ];
            if (q.every(Boolean)) {
              const pts = q.map(pt => [pt.x, pt.y]);
              state.cellHits.push({ gx, gy, pts });
              const isHov = state.hoveredCell && state.hoveredCell.gx === gx && state.hoveredCell.gy === gy;
              if (isHov) {
                ctx.beginPath();
                ctx.moveTo(pts[0][0], pts[0][1]);
                for (let i = 1; i < 4; i++) ctx.lineTo(pts[i][0], pts[i][1]);
                ctx.closePath();
                ctx.fillStyle = 'rgba(52, 211, 153, 0.25)';
                ctx.fill();
                ctx.strokeStyle = '#34d399';
                ctx.lineWidth = 1.6;
                ctx.stroke();
              }
            }
          }
        }
      }

      // Recessed slate corridors, inset guidance lights and illuminated door thresholds (always visible in 4x4 hallway plans!).
      if (state.rooms.length) {
        for (let row=0; row<=rows; row++) {
          const z = (row-rows/2)*CELL_SIZE;
          pushBox(polys,-halfWWorld+.48,.01,z-.43,halfWWorld-.48,.07,z+.43,'#20354e',
            {basis,topColor:'#314866',depthBias:60});
          for (const edge of [-.36,.36]) pushBox(polys,-halfWWorld+.48,.07,z+edge,halfWWorld-.48,.08,z+edge+.024,
            '#72d6ee',{basis,unlit:true,alpha:.66,depthBias:59});
        }
        for (let col=0; col<=cols; col++) {
          const x = (col-cols/2)*CELL_SIZE;
          pushBox(polys,x-.43,.01,-halfDWorld+.48,x+.43,.07,halfDWorld-.48,'#20354e',
            {basis,topColor:'#314866',depthBias:58});
          for (let row=0; row<=rows; row++) {
            const z = (row-rows/2)*CELL_SIZE;
            pushBox(polys,x-.1,.07,z-.1,x+.1,.085,z+.1,'#93c5fd',{basis,unlit:true,depthBias:57});
          }
        }
      }
      // 3. Build 3D Persisted Rooms (or Expansions Fallback)
      const roomCenters3D = new Map();
      const labelCandidates = [];

      const renderList = state.rooms.length
        ? state.rooms.map(r => ({ kind: 'floorplan', room: r }))
        : state.expansions.map((exp, idx) => ({
            kind: 'expansion',
            room: {
              id: exp.id,
              label: exp.source_project || exp.id,
              room_type: exp.source_project || 'executive',
              status: exp.status === 'built' ? 'active' : 'planned',
              grid_x: idx % cols,
              grid_y: Math.floor(idx / cols),
              width: 1,
              height: 1,
              workers: [],
            },
          }));

      // Determine camera-facing wall cutaway flags dynamically from camera position
      const camWorldX = basis.pos[0];
      const camWorldZ = basis.pos[2];

      for (const item of renderList) {
        const r = item.room;
        const pad = 0.43;
        const c0 = cellToWorld(r.grid_x || 0, r.grid_y || 0, cols, rows);
        const c1 = cellToWorld((r.grid_x || 0) + (r.width || 1), (r.grid_y || 0) + (r.height || 1), cols, rows);
        const x0 = c0.x + pad, z0 = c0.z + pad;
        const x1 = c1.x - pad, z1 = c1.z - pad;
        const cx = (x0 + x1) * 0.5;
        const cz = (z0 + z1) * 0.5;
        const basePal = paletteForRoom(r.room_type);
        const pal = (r.department && r.department.accent_color)
          ? { ...basePal, accent: r.department.accent_color }
          : basePal;
        const isPlanned = r.status === 'planned';
        const isDormant = r.status === 'inactive' || (r.department && r.department.status === 'dormant');
        const isSelected = state.selectedRoomId === r.id;
        const isHovered = state.hoveredRoomId === r.id;
        const wallH = isPlanned ? WALL_H_PLANNED : state.zoomedRoomId && state.zoomedRoomId !== r.id ? 0.22 : WALL_H_ACTIVE;
        const wallT = 0.08;
        const sessions = state.activityByRoom.get(r.id) || [];
        const hasGaps = !!(r.department_id && state.unmetByDept.has(r.department_id));

        roomCenters3D.set(r.id, { x: cx, y: wallH * 0.85, z: cz, dept: r.department_id, room: r });

        const trimCol = isSelected
          ? '#ffffff'
          : isHovered
          ? '#93c5fd'
          : hasGaps
          ? '#f59e0b'
          : isPlanned
          ? '#a78bfa'
          : pal.accent;

        // Room Floor Slab
        pushBox(polys, x0, 0.02, z0, x1, 0.14, z1, pal.wall, {
          basis,
          depthBias: 28,
          topColor: isDormant ? '#111827' : pal.floor,
          stroke: trimCol,
          strokeW: isSelected || isHovered ? 1.8 : 1.0,
          roomId: r.id,
          alpha: isPlanned ? 0.62 : 0.96,
        });

        // Camera-aware cutaway walls: full height on walls AWAY from camera, sleek glass curb on front walls
        const backNegZ = camWorldZ > cz;
        const backPosZ = !backNegZ;
        const backNegX = camWorldX > cx;
        const backPosX = !backNegX;

        const wallAlpha = isPlanned ? 0.42 : 0.88;
        const glassAlpha = isPlanned ? 0.22 : (state.zoomedRoomId === r.id ? 0.16 : 0.34);
        const curbH = state.zoomedRoomId === r.id ? 0.08 : FRONT_CURB_H;

        // North wall (-Z)
        pushBox(polys, x0, 0.14, z0, x1, 0.14 + (backNegZ ? wallH : curbH), z0 + wallT, backNegZ ? pal.wall : pal.accent, {
          basis, topColor: trimCol, stroke: backNegZ ? 'rgba(148,163,184,0.22)' : trimCol, alpha: backNegZ ? wallAlpha : glassAlpha, roomId: r.id,
        });
        // Leave the south door open for the route from every office to the hall.
        for (const [left,right] of [[x0,cx-.35],[cx+.35,x1]]) {
          pushBox(polys,left,.14,z1-wallT,right,.14+(backPosZ ? wallH : curbH),z1,
            backPosZ ? pal.wall : pal.accent,{basis,topColor:trimCol,alpha:backPosZ ? wallAlpha : glassAlpha,roomId:r.id});
        }
        pushBox(polys,cx-.35,.07,z1-.04,cx+.35,.14,z1+.14,trimCol,{basis,unlit:true,roomId:r.id});
        // West wall (-X)
        pushBox(polys, x0, 0.14, z0 + wallT, x0 + wallT, 0.14 + (backNegX ? wallH : curbH), z1 - wallT, backNegX ? pal.wall : pal.accent, {
          basis, topColor: trimCol, stroke: backNegX ? 'rgba(148,163,184,0.22)' : trimCol, alpha: backNegX ? wallAlpha : glassAlpha, roomId: r.id,
        });
        // East wall (+X)
        pushBox(polys, x1 - wallT, 0.14, z0 + wallT, x1, 0.14 + (backPosX ? wallH : curbH), z1 - wallT, backPosX ? pal.wall : pal.accent, {
          basis, topColor: trimCol, stroke: backPosX ? 'rgba(148,163,184,0.22)' : trimCol, alpha: backPosX ? wallAlpha : glassAlpha, roomId: r.id,
        });

        // Glowing architectural glass window strip on back walls
        if (!isPlanned && !isDormant && wallH > 1) {
          if (backNegZ) {
            pushBox(polys, x0 + 0.25, 0.56, z0 + wallT, x1 - 0.25, 0.94, z0 + wallT + 0.02, pal.accent, {
              basis, unlit: true, alpha: 0.28, stroke: pal.accent, strokeW: 0.6, roomId: r.id,
            });
          } else {
            pushBox(polys, x0 + 0.18, 0.56, z1 - wallT - 0.02, cx - 0.4, 0.94, z1 - wallT, pal.accent, {
              basis, unlit: true, alpha: 0.28, stroke: pal.accent, strokeW: 0.6, roomId: r.id,
            });
          }
        }

        const isZoomedRoom = state.zoomedRoomId === r.id;
        const hasMeeting = sessions.some(s => s.kind === 'meeting') || [...journeys.values()].some(j => j.table === r.id && !j.returning);
        const hasWork = sessions.some(s => s.kind === 'work' || s.kind === 'review');

        // 3D Procedural Room Furniture & Real-Time Holographic Fixtures (returns exact desk/conference seat anchors!)
        let roomSeats = [];
        if (state.showFurniture && !isPlanned) {
          roomSeats = addRoomFurniture(polys, roomKindKey(r.room_type), x0 + 0.12, z0 + 0.12, x1 - 0.12, z1 - 0.12, 0.14, pal, basis, state.time, {
            isZoomed: isZoomedRoom,
            hasMeeting,
            hasWork,
          }) || [];
        }

        // Articulated 3D Worker Avatars: seated at desk chairs when working & around conference table during meetings!
        if (state.showWorkers && Array.isArray(r.workers) && r.workers.length) {
          const shown = r.workers.filter((w,i) => i<8 || journeys.has(w.employee_id));
          shown.forEach((worker, idx) => {
            const trip = journeys.get(worker.employee_id);
            if (trip) {
              if (trip.home !== r.id) return;
              const point = global.FSCampus.position(trip.points, trip.distance);
              const seatedAtTable = !point.moving && !trip.returning;
              if (point.moving) {
                trip._wasMoving = true;
                if (global.FSHqAudio) global.FSHqAudio.playEffect('footstep');
              } else if (trip._wasMoving && seatedAtTable) {
                trip._wasMoving = false;
                if (global.FSHqAudio) global.FSHqAudio.playEffect('seat_arrive');
              }
              add3DWorker(polys, worker, point.x, 0.14, point.z, basis, trip.returning ? null : 'meeting', state.time, {
                isZoomedRoom: state.zoomedRoomId === trip.table,
                isMoving: point.moving,
                seated: seatedAtTable,
                facing: seatedAtTable ? (trip.seatFacing || 'north') : 'north',
              });
              return;
            }
            const actKind = state.activityByWorker.get(worker.employee_id) || (hasWork ? 'work' : null);
            if ((actKind === 'work' || actKind === 'review') && global.FSHqAudio) {
              global.FSHqAudio.playEffect('typing');
            }
            const seat = roomSeats[idx];
            if (seat) {
              add3DWorker(polys, worker, seat.x, 0.14, seat.z, basis, actKind, state.time, {
                isZoomedRoom,
                isMoving: false,
                seated: true,
                facing: seat.facing,
              });
            } else {
              const extraIdx = Math.max(0, idx - roomSeats.length);
              const baseAngle = (extraIdx / Math.max(1, shown.length)) * Math.PI * 2 + 0.65;
              const radX = Math.min((x1 - x0) * 0.28, 0.56);
              const radZ = Math.min((z1 - z0) * 0.28, 0.52);
              const wx = cx + Math.cos(baseAngle) * radX;
              const wz = cz + Math.sin(baseAngle) * radZ;
              add3DWorker(polys, worker, wx, 0.14, wz, basis, actKind, state.time, {
                isZoomedRoom,
                isMoving: false,
                seated: true,
                facing: wz > cz ? 'north' : 'south',
              });
            }
          });
        }

        // Floor hit polygon for crisp room picking
        const hp = [
          project(x0, 0.15, z0, basis),
          project(x1, 0.15, z0, basis),
          project(x1, 0.15, z1, basis),
          project(x0, 0.15, z1, basis),
        ];
        if (hp.every(Boolean)) {
          const depth = (hp[0].z + hp[1].z + hp[2].z + hp[3].z) * 0.25;
          state.roomHits.push({ room: r, pts: hp.map(p => [p.x, p.y]), depth });
        }

        // Anchor for smart non-overlapping screen-space room label
        const lblAnchor = project(cx, wallH + 0.24, cz, basis);
        if (!state.zoomedRoomId && lblAnchor && lblAnchor.x > -40 && lblAnchor.x < w + 40 && lblAnchor.y > 26 && lblAnchor.y < h - 32) {
          labelCandidates.push({
            room: r,
            x: lblAnchor.x,
            y: lblAnchor.y,
            depth: lblAnchor.z,
            priority: (isSelected ? 1000 : 0) + (isHovered ? 500 : 0) + (sessions.length ? 200 : 0) + ((r.workers || []).length * 10),
            accent: trimCol,
            sessionsCount: sessions.length,
            workersCount: (r.workers || []).length,
            hasGaps,
            isSelected,
            isHovered,
          });
        }
      }

      // 4. Depth-sort & draw all 3D polygons and 2.5D custom worker sprites (painter's algorithm)
      polys.sort((a, b) => b.depth - a.depth);
      for (const p of polys) {
        if (p.customSprite) {
          const cs = p.customSprite;
          ctx.save();
          if (cs.isSelected || cs.isHovered) {
            ctx.shadowColor = cs.isSelected ? '#ffffff' : cs.accent;
            ctx.shadowBlur = cs.isSelected ? 12 : 8;
          }
          ctx.drawImage(cs.img, cs.x, cs.y, cs.w, cs.h);
          ctx.restore();
          continue;
        }
        ctx.beginPath();
        ctx.moveTo(p.pts[0][0], p.pts[0][1]);
        for (let i = 1; i < p.pts.length; i++) ctx.lineTo(p.pts[i][0], p.pts[i][1]);
        ctx.closePath();
        ctx.fillStyle = p.fill;
        ctx.fill();
        if (p.stroke) {
          ctx.strokeStyle = p.stroke;
          ctx.lineWidth = p.strokeW;
          ctx.stroke();
        }
      }

      // 5. 3D Parabolic Collaboration Arcs + Live Activity Beacons
      if (state.showActivity) {
        // Activity beacon rings above rooms with open persisted sessions
        for (const [rid, info] of roomCenters3D.entries()) {
          const sess = state.activityByRoom.get(rid) || [];
          if (!sess.length) continue;
          const p = project(info.x, info.y + 0.36, info.z, basis);
          if (!p) continue;
          const pulse = state.reducedMotion ? 1 : (0.85 + 0.25 * Math.sin(state.time * 3.5));
          const col = sess[0].kind === 'review' ? '#34d399' : sess[0].kind === 'context_request' ? '#fbbf24' : '#38bdf8';
          ctx.save();
          ctx.beginPath();
          ctx.arc(p.x, p.y, 10 * pulse, 0, Math.PI * 2);
          ctx.strokeStyle = col;
          ctx.lineWidth = 2;
          ctx.globalAlpha = 0.72;
          ctx.stroke();
          ctx.beginPath();
          ctx.arc(p.x, p.y, 4.2, 0, Math.PI * 2);
          ctx.fillStyle = col;
          ctx.globalAlpha = 0.96;
          ctx.fill();
          ctx.restore();
        }

        // Cross-department parabolic 3D arcs
        const execRoom = Array.from(roomCenters3D.values()).find(v => v.dept === 'executive') || Array.from(roomCenters3D.values())[0];
        for (const [rid, sess] of state.activityByRoom.entries()) {
          const cross = sess.find(s => s.kind === 'cross_department' || s.kind === 'meeting');
          const dest = roomCenters3D.get(rid);
          if (!cross || !dest || !execRoom || dest.room.id === execRoom.room.id) continue;
          const steps = 18;
          ctx.save();
          ctx.beginPath();
          let started = false;
          for (let i = 0; i <= steps; i++) {
            const u = i / steps;
            const ax = execRoom.x + (dest.x - execRoom.x) * u;
            const az = execRoom.z + (dest.z - execRoom.z) * u;
            const ay = 1.0 + Math.sin(u * Math.PI) * 2.4;
            const pt = project(ax, ay, az, basis);
            if (!pt) continue;
            if (!started) { ctx.moveTo(pt.x, pt.y); started = true; }
            else ctx.lineTo(pt.x, pt.y);
          }
          ctx.strokeStyle = 'rgba(34, 211, 238, 0.75)';
          ctx.lineWidth = 2;
          ctx.setLineDash([6, 5]);
          ctx.stroke();
          ctx.setLineDash([]);

          // Moving luminous packet along arc
          if (!state.reducedMotion) {
            const u = (state.time * 0.45) % 1;
            const px = execRoom.x + (dest.x - execRoom.x) * u;
            const pz = execRoom.z + (dest.z - execRoom.z) * u;
            const py = 1.0 + Math.sin(u * Math.PI) * 2.4;
            const pt = project(px, py, pz, basis);
            if (pt) {
              ctx.beginPath();
              ctx.arc(pt.x, pt.y, 4, 0, Math.PI * 2);
              ctx.fillStyle = '#67e8f9';
              ctx.fill();
            }
          }
          ctx.restore();
        }
      }

      // 6. Smart Non-Overlapping Screen-Space Glass Room Labels
      if (state.showLabels && labelCandidates.length) {
        labelCandidates.sort((a, b) => (b.priority - a.priority) || (a.depth - b.depth));
        const placedBoxes = [];
        ctx.save();
        ctx.font = '600 11px "Manrope", -apple-system, sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';

        for (const c of labelCandidates) {
          const rawName = String(c.room.label || c.room.department_name || c.room.id || '');
          const shortName = rawName.length > 20 ? rawName.slice(0, 19) + '…' : rawName;
          const badge = c.workersCount > 0 ? ` · ${c.workersCount}` : '';
          const text = shortName + badge;
          const tw = Math.ceil(ctx.measureText(text).width) + 18;
          const th = 22;
          let lx = Math.max(tw * 0.5 + 8, Math.min(w - tw * 0.5 - 8, c.x));
          let ly = Math.max(46, Math.min(h - 44, c.y));

          // Collision solver: try exact position, then small vertical offsets; skip if still colliding (unless selected/hovered)
          let chosen = null;
          const offsets = [0, -24, 24, -46, 46];
          for (const dy of offsets) {
            const ty = ly + dy;
            if (ty < 42 || ty > h - 42) continue;
            const box = { x0: lx - tw * 0.5 - 3, y0: ty - th * 0.5 - 3, x1: lx + tw * 0.5 + 3, y1: ty + th * 0.5 + 3 };
            const collides = placedBoxes.some(b => !(box.x1 < b.x0 || box.x0 > b.x1 || box.y1 < b.y0 || box.y0 > b.y1));
            if (!collides || c.isSelected || c.isHovered) {
              chosen = { x: lx, y: ty, box };
              break;
            }
          }
          if (!chosen) continue;
          placedBoxes.push(chosen.box);

          // Leader line from room top to pill if nudged
          if (Math.abs(chosen.y - c.y) > 4) {
            ctx.beginPath();
            ctx.moveTo(c.x, c.y);
            ctx.lineTo(chosen.x, chosen.y + (chosen.y < c.y ? th * 0.5 : -th * 0.5));
            ctx.strokeStyle = 'rgba(148, 163, 184, 0.35)';
            ctx.lineWidth = 1;
            ctx.stroke();
          }

          // Rounded glass pill
          const rx = chosen.x - tw * 0.5;
          const ry = chosen.y - th * 0.5;
          const rRad = 11;
          ctx.beginPath();
          ctx.moveTo(rx + rRad, ry);
          ctx.lineTo(rx + tw - rRad, ry);
          ctx.quadraticCurveTo(rx + tw, ry, rx + tw, ry + rRad);
          ctx.lineTo(rx + tw, ry + th - rRad);
          ctx.quadraticCurveTo(rx + tw, ry + th, rx + tw - rRad, ry + th);
          ctx.lineTo(rx + rRad, ry + th);
          ctx.quadraticCurveTo(rx, ry + th, rx, ry + th - rRad);
          ctx.lineTo(rx, ry + rRad);
          ctx.quadraticCurveTo(rx, ry, rx + rRad, ry);
          ctx.closePath();

          ctx.fillStyle = c.isSelected
            ? 'rgba(37, 99, 235, 0.92)'
            : c.isHovered
            ? 'rgba(30, 58, 138, 0.92)'
            : 'rgba(9, 15, 29, 0.86)';
          ctx.fill();
          ctx.strokeStyle = c.isSelected || c.isHovered ? '#93c5fd' : c.accent;
          ctx.lineWidth = c.isSelected ? 1.5 : 1;
          ctx.stroke();

          ctx.fillStyle = '#f8fafc';
          ctx.fillText(text, chosen.x, chosen.y + 0.5);
        }
        ctx.restore();
      }

      // 6b. Floating 3D Employee Nameplates (when zoomed into room, hovered, selected, or speaking)
      if (state.showWorkers && state.workerTags.length) {
        const nowMs = Date.now();
        ctx.save();
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        const sortedTags = state.workerTags.slice().sort((a, b) => b.depth - a.depth);
        for (const wt of sortedTags) {
          const isSpeakingNow = Boolean(state.activeSpeakerId && state.activeSpeakerId === wt.worker.employee_id);
          const bubble = state.workerBubbles.get(wt.worker.employee_id);
          const hasBubble = Boolean(bubble && bubble.expiresAt > nowMs);
          if (bubble && !hasBubble) state.workerBubbles.delete(wt.worker.employee_id);
          if (!wt.isZoomedRoom && !wt.isHovered && !wt.isSelected && !hasBubble && !isSpeakingNow) continue;

          const isHuman = Boolean(wt.worker.is_human || wt.worker.employee_type === 'human');
          const name = String(wt.worker.display_name || wt.worker.employee_id || 'Staff');
          const shortNm = name.length > 22 ? name.slice(0, 21) + '…' : name;
          const statusDot = isSpeakingNow
            ? '🔊 '
            : isHuman
            ? '★ '
            : wt.activeKind === 'meeting' || wt.activeKind === 'cross_department'
            ? '● '
            : wt.activeKind === 'work' || wt.activeKind === 'review'
            ? '◆ '
            : '';
          ctx.font = '700 10.5px "Manrope", -apple-system, sans-serif';
          const tw = Math.ceil(ctx.measureText(statusDot + shortNm).width) + 16;
          const th = 20;
          const px = Math.max(tw * 0.5 + 8, Math.min(w - tw * 0.5 - 8, wt.x));
          const py = Math.max(36, Math.min(h - 32, wt.y - 6));

          if (isSpeakingNow) {
            const pulseR = state.reducedMotion ? 16 : (14 + 5 * Math.abs(Math.sin(state.time * 6)));
            ctx.save();
            ctx.beginPath();
            ctx.arc(px, py + 12, pulseR, 0, Math.PI * 2);
            ctx.strokeStyle = 'rgba(52, 211, 153, 0.78)';
            ctx.lineWidth = 2;
            ctx.stroke();
            ctx.restore();
          }

          ctx.fillStyle = isSpeakingNow
            ? 'rgba(5, 150, 105, 0.94)'
            : wt.isSelected
            ? 'rgba(14, 165, 233, 0.94)'
            : isHuman
            ? 'rgba(12, 42, 38, 0.92)'
            : 'rgba(8, 13, 28, 0.88)';
          ctx.strokeStyle = isSpeakingNow ? '#6ee7b7' : wt.isSelected ? '#ffffff' : (isHuman ? '#5eead4' : (wt.activeKind ? '#34d399' : 'rgba(148,163,184,0.55)'));
          ctx.lineWidth = (wt.isSelected || isSpeakingNow) ? 1.6 : 1;
          ctx.beginPath();
          if (ctx.roundRect) ctx.roundRect(px - tw * 0.5, py - th * 0.5, tw, th, 9);
          else ctx.rect(px - tw * 0.5, py - th * 0.5, tw, th);
          ctx.fill();
          ctx.stroke();

          ctx.fillStyle = '#f8fafc';
          ctx.fillText(statusDot + shortNm, px, py + 0.5);

          // Live 3D speech bubble directly above employee head after interaction
          if (hasBubble) {
            const msg = bubble.text.length > 44 ? bubble.text.slice(0, 43) + '…' : bubble.text;
            ctx.font = '600 11px "Manrope", -apple-system, sans-serif';
            const bw = Math.min(280, Math.ceil(ctx.measureText(msg).width) + 22);
            const bh = 26;
            const bx = Math.max(bw * 0.5 + 10, Math.min(w - bw * 0.5 - 10, px));
            const by = Math.max(46, py - 28);
            ctx.fillStyle = 'rgba(15, 23, 42, 0.96)';
            ctx.strokeStyle = '#38bdf8';
            ctx.lineWidth = 1.4;
            ctx.beginPath();
            if (ctx.roundRect) ctx.roundRect(bx - bw * 0.5, by - bh * 0.5, bw, bh, 11);
            else ctx.rect(bx - bw * 0.5, by - bh * 0.5, bw, bh);
            ctx.fill();
            ctx.stroke();
            ctx.fillStyle = '#e0f2fe';
            ctx.fillText(msg, bx, by + 0.5, bw - 16);
          }
        }
        ctx.restore();
      }

      // Empty state message if no persisted rooms exist
      if (!renderList.length) {
        ctx.save();
        ctx.font = '600 14px "Manrope", sans-serif';
        ctx.fillStyle = '#94a3b8';
        ctx.textAlign = 'center';
        ctx.fillText('No persisted rooms yet. Click "Create default floorplan" to lay out the 3D campus.', w * 0.5, h * 0.5);
        ctx.restore();
      }
    }

    function resize() {
      const rect = canvas.getBoundingClientRect();
      if (rect.width < 10 || rect.height < 10) return;
      state.dpr = Math.min(2, window.devicePixelRatio || 1);
      state.width = rect.width;
      state.height = rect.height;
      canvas.width = Math.round(rect.width * state.dpr);
      canvas.height = Math.round(rect.height * state.dpr);
      ctx.setTransform(state.dpr, 0, 0, state.dpr, 0, 0);
      if (state.active) renderFrame(0);
    }

    let lastTs = 0;
    function tick(ts) {
      if (!state.active) { state.rafId = null; return; }
      const dt = lastTs ? Math.min(0.05, (ts - lastTs) / 1000) : 0.016;
      lastTs = ts;
      renderFrame(dt);
      state.rafId = window.requestAnimationFrame(tick);
    }

    function startLoop() {
      if (state.rafId) return;
      lastTs = 0;
      state.rafId = window.requestAnimationFrame(tick);
    }

    function stopLoop() {
      if (state.rafId) {
        window.cancelAnimationFrame(state.rafId);
        state.rafId = null;
      }
    }

    function hitTest(clientX, clientY) {
      const rect = canvas.getBoundingClientRect();
      const px = clientX - rect.left;
      const py = clientY - rect.top;

      // 1. Workers (closest first)
      const wHits = state.workerHits.slice().sort((a, b) => a.depth - b.depth);
      for (const wh of wHits) {
        if (Math.hypot(px - wh.x, py - wh.y) <= wh.r) {
          return { kind: 'worker', worker: wh.worker };
        }
      }
      // 2. Rooms (closest first)
      const rHits = state.roomHits.slice().sort((a, b) => a.depth - b.depth);
      for (const rh of rHits) {
        if (pointInPoly(px, py, rh.pts)) {
          return { kind: 'room', room: rh.room };
        }
      }
      // 3. Architect empty cells
      if (state.architectMode && state.architectTool !== 'inspect') {
        for (const ch of state.cellHits) {
          if (pointInPoly(px, py, ch.pts)) {
            return { kind: 'cell', gx: ch.gx, gy: ch.gy };
          }
        }
      }
      return null;
    }

    // Mouse / pointer + multi-touch pinch-to-zoom controls
    const activePointers = new Map();
    let pinchStartDist = 0;
    let pinchLastCenter = null;

    function getTwoPointers() {
      const vals = Array.from(activePointers.values());
      return vals.length >= 2 ? [vals[0], vals[1]] : null;
    }

    canvas.addEventListener('contextmenu', e => e.preventDefault());
    canvas.addEventListener('pointerdown', (e) => {
      activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      state.autoOrbit = false;
      try { canvas.setPointerCapture(e.pointerId); } catch (_) {}

      const pair = getTwoPointers();
      if (pair) {
        // Two-finger pinch-to-zoom & pan on mobile/touchscreens
        state.dragging = false;
        state.dragMoved = true;
        pinchStartDist = Math.hypot(pair[1].x - pair[0].x, pair[1].y - pair[0].y) || 1;
        pinchLastCenter = { x: (pair[0].x + pair[1].x) * 0.5, y: (pair[0].y + pair[1].y) * 0.5 };
        canvas.classList.add('is-panning');
        return;
      }

      state.dragging = true;
      state.dragMoved = false;
      state.dragMode = (e.button === 2 || e.shiftKey) ? 'pan' : 'orbit';
      state.lastX = e.clientX;
      state.lastY = e.clientY;
      canvas.classList.add('is-panning');
    });

    canvas.addEventListener('pointermove', (e) => {
      if (activePointers.has(e.pointerId)) {
        activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      }
      const pair = getTwoPointers();
      if (pair) {
        const dist = Math.hypot(pair[1].x - pair[0].x, pair[1].y - pair[0].y) || 1;
        const center = { x: (pair[0].x + pair[1].x) * 0.5, y: (pair[0].y + pair[1].y) * 0.5 };
        if (pinchStartDist > 0) {
          const ratio = pinchStartDist / dist;
          state.target.dist = Math.max(3.6, Math.min(44, state.target.dist * ratio));
        }
        if (pinchLastCenter) {
          const dx = center.x - pinchLastCenter.x;
          const dy = center.y - pinchLastCenter.y;
          const scale = state.target.dist * 0.0022;
          const cy = Math.cos(state.target.yaw);
          const sy = Math.sin(state.target.yaw);
          state.target.tx -= (dx * cy + dy * sy) * scale;
          state.target.tz -= (-dx * sy + dy * cy) * scale;
        }
        pinchStartDist = dist;
        pinchLastCenter = center;
        state.dragMoved = true;
        return;
      }

      if (state.dragging) {
        const dx = e.clientX - state.lastX;
        const dy = e.clientY - state.lastY;
        if (Math.hypot(dx, dy) > 4) state.dragMoved = true;
        state.lastX = e.clientX;
        state.lastY = e.clientY;
        if (state.dragMode === 'orbit') {
          state.target.yaw -= dx * 0.0085;
          state.target.pitch = Math.max(0.28, Math.min(1.42, state.target.pitch + dy * 0.0075));
        } else {
          const scale = state.target.dist * 0.0022;
          const cy = Math.cos(state.target.yaw);
          const sy = Math.sin(state.target.yaw);
          state.target.tx -= (dx * cy + dy * sy) * scale;
          state.target.tz -= (-dx * sy + dy * cy) * scale;
        }
        return;
      }

      const hit = hitTest(e.clientX, e.clientY);
      state.hoveredWorkerId = hit && hit.kind === 'worker' ? hit.worker.employee_id : null;
      state.hoveredRoomId = hit && hit.kind === 'room' ? hit.room.id : null;
      state.hoveredCell = hit && hit.kind === 'cell' ? { gx: hit.gx, gy: hit.gy } : null;
      canvas.style.cursor = hit ? 'pointer' : 'grab';
      onHoverInfo(hit, e);
    });

    function endPointer(e, allowTap) {
      activePointers.delete(e.pointerId);
      if (activePointers.size < 2) {
        pinchStartDist = 0;
        pinchLastCenter = null;
      }
      const wasDrag = state.dragMoved;
      if (activePointers.size === 0) {
        state.dragging = false;
        canvas.classList.remove('is-panning');
      } else if (activePointers.size === 1) {
        const remaining = Array.from(activePointers.values())[0];
        state.dragging = true;
        state.dragMode = 'orbit';
        state.lastX = remaining.x;
        state.lastY = remaining.y;
      }
      try { canvas.releasePointerCapture(e.pointerId); } catch (_) {}
      if (allowTap && !wasDrag && activePointers.size === 0) {
        const hit = hitTest(e.clientX, e.clientY);
        if (!hit) return;
        if (hit.kind === 'worker') {
          state.selectedWorkerId = hit.worker.employee_id;
          focusWorker(hit.worker);
          onSelectWorker(hit.worker);
        } else if (hit.kind === 'room') {
          state.selectedRoomId = hit.room.id;
          state.selectedWorkerId = null;
          zoomIntoRoom(hit.room);
          onSelectRoom(hit.room);
        } else if (hit.kind === 'cell') {
          onArchitectCell(hit.gx, hit.gy);
        }
      }
    }

    canvas.addEventListener('pointerup', (e) => endPointer(e, true));
    canvas.addEventListener('pointercancel', (e) => endPointer(e, false));

    canvas.addEventListener('wheel', (e) => {
      e.preventDefault();
      const mult = e.deltaY > 0 ? 1.1 : 0.91;
      state.target.dist = Math.max(3.6, Math.min(44, state.target.dist * mult));
    }, { passive: false });

    function zoomIntoRoom(room) {
      if (!room) return;
      room = state.rooms.find(r => r.id === room.id) || room;
      state.zoomedRoomId = room.id;
      state.selectedRoomId = room.id;
      const { cols, rows } = gridCenter();
      const c = cellToWorld((room.grid_x || 0) + (room.width || 1) * 0.5, (room.grid_y || 0) + (room.height || 1) * 0.5, cols, rows);
      const roomSpan = Math.max(room.width || 1, room.height || 1) * CELL_SIZE;
      state.target.tx = c.x;
      state.target.ty = 0.52;
      state.target.tz = c.z;
      state.target.pitch = room.room_type === 'boardroom' ? 0.82 : 0.52;
      if (room.room_type === 'boardroom') state.target.yaw = 0.12;
      state.target.dist = Math.max(4.8, Math.min(8.2, roomSpan * 2.15));
      state.autoOrbit = false;
    }

    function focusWorker(worker) {
      if (!worker) return;
      state.selectedWorkerId = worker.employee_id;
      const hit = state.workerHits.find((h) => h.worker.employee_id === worker.employee_id);
      if (hit) {
        state.target.tx = hit.wx;
        state.target.ty = 0.58;
        state.target.tz = hit.wz;
        state.target.pitch = 0.44;
        state.target.dist = Math.min(state.target.dist, 4.4);
      }
      // Also set zoomedRoomId to the worker's room so cutaway walls stay low
      const room = state.rooms.find((r) => (r.workers || []).some((w) => w.employee_id === worker.employee_id));
      if (room) {
        state.zoomedRoomId = room.id;
        state.selectedRoomId = room.id;
      }
      state.autoOrbit = false;
    }

    function exitZoom() {
      state.zoomedRoomId = null;
      state.selectedWorkerId = null;
      fitCamera('orbit');
    }

    function focusRoom(room) {
      zoomIntoRoom(room);
    }

    let hasInitialFit = false;

    function fitCamera(preset) {
      const { cols, rows } = gridCenter();
      let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
      const source = state.rooms.length ? state.rooms : [];
      if (source.length) {
        for (const r of source) {
          const c0 = cellToWorld(r.grid_x || 0, r.grid_y || 0, cols, rows);
          const c1 = cellToWorld((r.grid_x || 0) + (r.width || 1), (r.grid_y || 0) + (r.height || 1), cols, rows);
          minX = Math.min(minX, c0.x, c1.x);
          maxX = Math.max(maxX, c0.x, c1.x);
          minZ = Math.min(minZ, c0.z, c1.z);
          maxZ = Math.max(maxZ, c0.z, c1.z);
        }
      } else {
        minX = -cols * CELL_SIZE * 0.5;
        maxX = cols * CELL_SIZE * 0.5;
        minZ = -rows * CELL_SIZE * 0.5;
        maxZ = rows * CELL_SIZE * 0.5;
      }
      const span = Math.max(8, Math.max(maxX - minX, maxZ - minZ));
      state.target.tx = (minX + maxX) * 0.5;
      state.target.ty = 0.25;
      state.target.tz = (minZ + maxZ) * 0.5;
      if (preset === 'low') {
        state.target.yaw = 0.58;
        state.target.pitch = 0.34;
        state.target.dist = Math.max(10.5, span * 0.72);
      } else if (preset === 'aerial') {
        state.target.yaw = 0.02;
        state.target.pitch = 1.32;
        state.target.dist = Math.max(13.5, span * 1.21);
      } else {
        state.target.yaw = 0.42;
        state.target.pitch = 0.68;
        state.target.dist = Math.max(12.2, span * 1.24);
      }
      state.target.dist *= state.width < state.height ? 1.22 : 1.08;
      if (!hasInitialFit) {
        // Snap immediately on first load so campus opens framed cleanly
        state.cam.tx = state.target.tx;
        state.cam.ty = state.target.ty;
        state.cam.tz = state.target.tz;
        state.cam.yaw = state.target.yaw;
        state.cam.pitch = state.target.pitch;
        state.cam.dist = state.target.dist;
      }
    }

    window.addEventListener('resize', resize);

    return {
      setActive(flag) {
        state.active = !!flag;
        if (state.active) {
          resize();
          startLoop();
        } else {
          stopLoop();
        }
      },
      setData(payload) {
        const previousCols = state.plan?.grid_cols;
        const layout = global.FSCampus.layout(payload.plan, payload.rooms || [], state.architectMode);
        state.plan = layout.plan;
        state.rooms = layout.rooms;
        updateJourneys(payload.activity || []);
        state.expansions = payload.expansions || [];
        state.activityByRoom = payload.activityByRoom || new Map();
        state.activityByWorker = payload.activityByWorker || new Map();
        state.unmetByDept = payload.unmetByDept || new Map();
        state.selectedRoomId = payload.selectedRoomId || state.selectedRoomId;
        if ((!hasInitialFit || previousCols !== state.plan?.grid_cols) && (state.rooms.length || state.expansions.length)) {
          fitCamera('orbit');
          hasInitialFit = true;
        }
        if (state.active) renderFrame(0);
      },
      setOptions(o) {
        if (o.showFurniture !== undefined) state.showFurniture = !!o.showFurniture;
        if (o.showWorkers !== undefined) state.showWorkers = !!o.showWorkers;
        if (o.showActivity !== undefined) state.showActivity = !!o.showActivity;
        if (o.showGrid !== undefined) state.showGrid = !!o.showGrid;
        if (o.showLabels !== undefined) state.showLabels = !!o.showLabels;
        if (o.reducedMotion !== undefined) {
          state.reducedMotion = !!o.reducedMotion;
          if (state.reducedMotion) state.autoOrbit = false;
        }
        if (o.architectMode !== undefined) state.architectMode = !!o.architectMode;
        if (o.architectTool !== undefined) state.architectTool = o.architectTool;
        if (o.selectedRoomId !== undefined) state.selectedRoomId = o.selectedRoomId;
      },
      setLighting(name) {
        if (LIGHTING_THEMES[name]) state.lighting = name;
      },
      toggleAutoOrbit() {
        if (state.reducedMotion) return false;
        state.autoOrbit = !state.autoOrbit;
        return state.autoOrbit;
      },
      setPreset(name) {
        state.zoomedRoomId = null;
        fitCamera(name);
      },
      zoomIntoRoom,
      focusWorker,
      exitZoom,
      setSelectedWorker(id) {
        state.selectedWorkerId = id || null;
      },
      setActiveSpeaker(id) {
        state.activeSpeakerId = id || null;
      },
      setWorkerBubble(employeeId, text, durationMs, meeting = false) {
        if (meeting) {
          for (const [id, bubble] of state.workerBubbles) if (bubble.meeting) state.workerBubbles.delete(id);
        }
        if (!employeeId || !text) return;
        state.workerBubbles.set(employeeId, {
          meeting, text: String(text),
          expiresAt: Date.now() + (durationMs || 14000),
        });
      },
      zoomBy(factor) {
        state.target.dist = Math.max(3.6, Math.min(44, state.target.dist * factor));
      },
      rotateBy(deltaYaw) {
        state.target.yaw += deltaYaw;
      },
      handleKeyDown(k) { state.keys.add(k.toLowerCase()); },
      handleKeyUp(k) { state.keys.delete(k.toLowerCase()); },
      resize,
    };
  }

  global.FSWorld3D = { create: create3DWorld };
})(window);
