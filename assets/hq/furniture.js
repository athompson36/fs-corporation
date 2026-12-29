/* FS-Corporation — Architectural Room Themes & Isometric / 2D Furniture Art Pack.
 * Driven strictly by persisted room_type and status. Zero invented operational state.
 */
(function (global) {
  'use strict';

  const SVG_NS = 'http://www.w3.org/2000/svg';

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

  const ROOM_THEMES = {
    conference: {
      label: 'Boardroom',
      floorA: '#1d3566', floorB: '#122244',
      wallLeft: '#1e3a8a', wallRight: '#172d6b',
      trim: '#93c5fd', accent: '#60a5fa',
    },
    workstation: {
      label: 'Engineering Studio',
      floorA: '#133a5c', floorB: '#0c253d',
      wallLeft: '#0f4c75', wallRight: '#0b3857',
      trim: '#38bdf8', accent: '#0ea5e9',
    },
    inspection: {
      label: 'Quality Lab',
      floorA: '#10423b', floorB: '#0a2b27',
      wallLeft: '#0f5c4e', wallRight: '#0b443a',
      trim: '#34d399', accent: '#10b981',
    },
    atelier: {
      label: 'Design Studio',
      floorA: '#3b2466', floorB: '#251642',
      wallLeft: '#4c1d95', wallRight: '#3b1575',
      trim: '#d8b4fe', accent: '#a855f7',
    },
    studio: {
      label: 'Media Studio',
      floorA: '#4a1d4f', floorB: '#2e1132',
      wallLeft: '#6b215f', wallRight: '#521849',
      trim: '#f0abfc', accent: '#e879f9',
    },
    campaign: {
      label: 'Marketing Suite',
      floorA: '#193b6b', floorB: '#102647',
      wallLeft: '#1e4b85', wallRight: '#163866',
      trim: '#7dd3fc', accent: '#38bdf8',
    },
    product: {
      label: 'Product Lab',
      floorA: '#1f3666', floorB: '#132242',
      wallLeft: '#2c4885', wallRight: '#203666',
      trim: '#a5b4fc', accent: '#818cf8',
    },
    sales: {
      label: 'Sales Suite',
      floorA: '#3e331c', floorB: '#292112',
      wallLeft: '#5c4820', wallRight: '#463718',
      trim: '#fde68a', accent: '#f5b942',
    },
    finance: {
      label: 'Finance Office',
      floorA: '#113c36', floorB: '#0b2623',
      wallLeft: '#165249', wallRight: '#103e37',
      trim: '#6ee7b7', accent: '#10b981',
    },
    compliance: {
      label: 'Compliance Office',
      floorA: '#283247', floorB: '#1a2130',
      wallLeft: '#334155', wallRight: '#263142',
      trim: '#cbd5e1', accent: '#94a3b8',
    },
    training: {
      label: 'Training Center',
      floorA: '#2f275c', floorB: '#1e183d',
      wallLeft: '#3f3180', wallRight: '#2f2461',
      trim: '#c4b5fd', accent: '#8b5cf6',
    },
    rack: {
      label: 'Operations Center',
      floorA: '#132f42', floorB: '#0c1e2b',
      wallLeft: '#16425b', wallRight: '#103145',
      trim: '#67e8f9', accent: '#06b6d4',
    },
    facilities: {
      label: 'Facilities Office',
      floorA: '#3a3022', floorB: '#241e15',
      wallLeft: '#52412c', wallRight: '#3d3020',
      trim: '#fcd34d', accent: '#f59e0b',
    },
    support: {
      label: 'Support Center',
      floorA: '#183a54', floorB: '#0f2638',
      wallLeft: '#1e4d70', wallRight: '#163b57',
      trim: '#7dd3fc', accent: '#38bdf8',
    },
    library: {
      label: 'Knowledge Library',
      floorA: '#2c254d', floorB: '#1c1733',
      wallLeft: '#3b3066', wallRight: '#2b234d',
      trim: '#c4b5fd', accent: '#a78bfa',
    },
    'research-library': {
      label: 'Investment Research',
      floorA: '#163854', floorB: '#0e2438',
      wallLeft: '#1d4c73', wallRight: '#143854',
      trim: '#7dd3fc', accent: '#38bdf8',
    },
    'portfolio-room': {
      label: 'Portfolio Strategy',
      floorA: '#114237', floorB: '#0b2b24',
      wallLeft: '#145c4b', wallRight: '#0f4438',
      trim: '#6ee7b7', accent: '#10b981',
    },
    'risk-lab': {
      label: 'Investment Risk Lab',
      floorA: '#3f2822', floorB: '#2a1a16',
      wallLeft: '#5c362c', wallRight: '#442720',
      trim: '#fca5a5', accent: '#f87171',
    },
    desk: {
      label: 'Workspace',
      floorA: '#1c2f4f', floorB: '#111d33',
      wallLeft: '#253c63', wallRight: '#1b2d4d',
      trim: '#93c5fd', accent: '#3b82f6',
    },
  };

  function furnitureKind(roomType) {
    const t = String(roomType || '').toLowerCase();
    if (t.includes('quality') || t.includes('qc') || t.includes('inspect')) return 'inspection';
    if (t.includes('design') || t.includes('art') || t.includes('atelier')) return 'atelier';
    if (t.includes('media') || t.includes('audio') || t.includes('video')) return 'studio';
    if (t.includes('market') || t.includes('campaign')) return 'campaign';
    if (t.includes('product') || t.includes('research')) return 'product';
    if (t.includes('sales') || t.includes('client')) return 'sales';
    if (t.includes('finance') || t.includes('treasury') || t.includes('accounting')) return 'finance';
    if (t.includes('compliance') || t.includes('legal') || t.includes('audit')) return 'compliance';
    if (t.includes('train') || t.includes('people') || t.includes('hr')) return 'training';
    if (t.includes('ops') || t.includes('operations') || t.includes('infra') || t.includes('server') || t.includes('security')) return 'rack';
    if (t.includes('construct') || t.includes('facilit')) return 'facilities';
    if (t.includes('support') || t.includes('success')) return 'support';
    if (t.includes('library') || t.includes('knowledge')) return 'library';
    if (t.includes('engine') || t.includes('hardware') || t.includes('dev')) return 'workstation';
    if (t.includes('executive') || t.includes('ceo') || t.includes('board') || t.includes('strategy')) return 'conference';
    return 'desk';
  }

  function themeFor(roomType) {
    const kind = furnitureKind(roomType);
    return ROOM_THEMES[kind] || ROOM_THEMES.desk;
  }

  /** Draw isometric architectural furniture centered around (cx, cy) on floor deck. */
  function drawIsoFurniture(g, kind, cx, cy, scale) {
    const s = scale || 1;
    const wrap = el('g', { transform: `translate(${cx}, ${cy}) scale(${s})` }, g);

    if (kind === 'conference') {
      // Executive glass oval table + holographic globe + chairs
      el('ellipse', { cx: 0, cy: 5, rx: 18, ry: 8.5, fill: 'rgba(15,23,42,0.7)', stroke: '#93c5fd', 'stroke-width': '1' }, wrap);
      el('ellipse', { cx: 0, cy: 3.5, rx: 16.5, ry: 7.2, fill: 'rgba(59,130,246,0.28)', stroke: '#bfdbfe', 'stroke-width': '0.7' }, wrap);
      // Floating holo-globe
      el('circle', { cx: 0, cy: -5, r: 5.2, fill: 'rgba(56,189,248,0.25)', stroke: '#7dd3fc', 'stroke-width': '0.8' }, wrap);
      el('ellipse', { cx: 0, cy: -5, rx: 5.2, ry: 2, fill: 'none', stroke: '#bae6fd', 'stroke-width': '0.6' }, wrap);
      el('line', { x1: 0, y1: -10.2, x2: 0, y2: 0.2, stroke: '#7dd3fc', 'stroke-width': '0.5', opacity: '0.65' }, wrap);
      // Executive chairs
      [[-17, 1], [17, 1], [-10, 11], [10, 11], [0, -6.5]].forEach(([x, y]) => {
        el('circle', { cx: x, cy: y, r: 2.3, fill: '#334155', stroke: '#93c5fd', 'stroke-width': '0.5' }, wrap);
      });
    } else if (kind === 'workstation') {
      // Isometric L-desk + dual glowing code monitors + tower
      el('polygon', { points: '-14,2 0,-5 15,2 1,9', fill: '#334155', stroke: '#94a3b8', 'stroke-width': '0.7' }, wrap);
      el('polygon', { points: '-14,2 1,9 1,14 -14,7', fill: '#1e293b' }, wrap);
      el('polygon', { points: '1,9 15,2 15,7 1,14', fill: '#0f172a' }, wrap);
      // Monitor 1
      el('polygon', { points: '-9,-1 -1,-5 -1,-11 -9,-7', fill: '#0c4a6e', stroke: '#38bdf8', 'stroke-width': '0.8' }, wrap);
      el('line', { x1: -7.5, y1: -6.5, x2: -2.5, y2: -9, stroke: '#7dd3fc', 'stroke-width': '0.8' }, wrap);
      el('line', { x1: -7.5, y1: -4.2, x2: -3.5, y2: -6.2, stroke: '#34d399', 'stroke-width': '0.8' }, wrap);
      // Monitor 2
      el('polygon', { points: '1,-5 9,-1 9,-7 1,-11', fill: '#0c4a6e', stroke: '#38bdf8', 'stroke-width': '0.8' }, wrap);
      el('line', { x1: 2.5, y1: -8.5, x2: 7.5, y2: -6, stroke: '#a78bfa', 'stroke-width': '0.8' }, wrap);
      // Workstation tower
      el('rect', { x: 9, y: 4, width: 4, height: 7, rx: 0.7, fill: '#1e293b', stroke: '#38bdf8', 'stroke-width': '0.6' }, wrap);
      el('circle', { cx: 11, cy: 6.5, r: 0.8, fill: '#34d399' }, wrap);
    } else if (kind === 'inspection') {
      // QC verification bench + optical scanner arch + status LEDs
      el('polygon', { points: '-15,4 0,-3 15,4 0,11', fill: '#1e293b', stroke: '#34d399', 'stroke-width': '0.8' }, wrap);
      el('polygon', { points: '-15,4 0,11 0,15 -15,8', fill: '#0f172a' }, wrap);
      // Scanner arch
      el('path', { d: 'M -9 3 L -9 -8 Q 0 -14 9 -8 L 9 3', fill: 'none', stroke: '#6ee7b7', 'stroke-width': '1.6' }, wrap);
      // Scan laser plane
      el('polygon', { points: '-7,-4 7,-4 5,4 -5,4', fill: 'rgba(52,211,153,0.22)' }, wrap);
      // Checkmark holo readout
      el('path', { d: 'M -3 -5 L -1 -3 L 3 -7', fill: 'none', stroke: '#34d399', 'stroke-width': '1.3', 'stroke-linecap': 'round' }, wrap);
    } else if (kind === 'atelier') {
      // Art & Design easel + color swatches + sculptural studio lamp
      el('polygon', { points: '-13,5 -2,0 11,6 0,11', fill: '#2e1065', stroke: '#c084fc', 'stroke-width': '0.7' }, wrap);
      // Tilted easel canvas
      el('polygon', { points: '-11,-10 3,-15 5,-2 -9,3', fill: '#1e1b4b', stroke: '#e9d5ff', 'stroke-width': '0.9' }, wrap);
      el('circle', { cx: -5, cy: -6, r: 2.6, fill: '#f472b6', opacity: '0.85' }, wrap);
      el('circle', { cx: -1, cy: -8, r: 2.2, fill: '#38bdf8', opacity: '0.85' }, wrap);
      el('circle', { cx: -2, cy: -4, r: 1.8, fill: '#34d399', opacity: '0.85' }, wrap);
      // Studio floor lamp
      el('line', { x1: 11, y1: 6, x2: 11, y2: -10, stroke: '#cbd5e1', 'stroke-width': '1.1' }, wrap);
      el('circle', { cx: 11, cy: -11, r: 2.8, fill: '#fde68a', opacity: '0.85' }, wrap);
    } else if (kind === 'studio') {
      // Media & Audio mixing console + glowing waveform + camera rig
      el('polygon', { points: '-15,3 0,-4 15,3 0,10', fill: '#1e1b4b', stroke: '#e879f9', 'stroke-width': '0.8' }, wrap);
      // Illuminated console faders
      [-9, -5, -1, 3, 7].forEach((fx, i) => {
        el('line', { x1: fx, y1: 2 + (i % 2), x2: fx + 2, y2: -1, stroke: i % 2 ? '#38bdf8' : '#f0abfc', 'stroke-width': '1.2' }, wrap);
      });
      // Floating audio waveform screen
      el('rect', { x: -10, y: -15, width: 20, height: 8, rx: 1.5, fill: 'rgba(15,23,42,0.85)', stroke: '#f0abfc', 'stroke-width': '0.8' }, wrap);
      el('path', { d: 'M -8 -11 L -5 -13 L -2 -9 L 1 -14 L 4 -9.5 L 7 -12 L 9 -11', fill: 'none', stroke: '#34d399', 'stroke-width': '1.1' }, wrap);
    } else if (kind === 'campaign') {
      // Marketing podium + animated banner (preserves campaign-podium & campaign-banner classes)
      el('path', {
        class: 'campaign-podium',
        d: 'M -12 5 L 0 -1 L 12 5 L 0 11 Z',
        fill: '#475569', stroke: '#bae6fd', 'stroke-width': '0.8',
      }, wrap);
      el('path', { d: 'M -12 5 L 0 11 L 0 15 L -12 9 Z', fill: '#1e293b' }, wrap);
      el('path', { d: 'M 12 5 L 0 11 L 0 15 L 12 9 Z', fill: '#0f172a' }, wrap);
      // Banner mast + cosmic pennant
      el('rect', { x: 5, y: -15, width: 1.4, height: 21, fill: '#cbd5e1' }, wrap);
      el('path', {
        class: 'campaign-banner',
        d: 'M 6.4 -15 L 18 -11 L 14 -7 L 18 -3 L 6.4 -5.5 Z',
        fill: '#38bdf8', stroke: '#bae6fd', 'stroke-width': '0.7',
      }, wrap);
      // Analytics mini board
      el('rect', { x: -13, y: -12, width: 12, height: 8, rx: 1.2, fill: '#0c1220', stroke: '#7dd3fc', 'stroke-width': '0.7' }, wrap);
      el('polyline', { points: '-11,-6 -8,-8 -6,-7 -3,-10', fill: 'none', stroke: '#34d399', 'stroke-width': '1.1' }, wrap);
    } else if (kind === 'product') {
      // Kanban wall board + prototype table
      el('rect', { x: -13, y: -15, width: 26, height: 11, rx: 1.5, fill: '#0f172a', stroke: '#818cf8', 'stroke-width': '0.8' }, wrap);
      [[-10, '#38bdf8'], [-4, '#a78bfa'], [2, '#34d399'], [8, '#f5b942']].forEach(([kx, col]) => {
        el('rect', { x: kx, y: -12.5, width: 4, height: 3, rx: 0.5, fill: col }, wrap);
        el('rect', { x: kx, y: -8.5, width: 4, height: 2.5, rx: 0.5, fill: col, opacity: '0.65' }, wrap);
      });
      el('polygon', { points: '-10,4 0,-1 10,4 0,9', fill: '#312e81', stroke: '#a5b4fc', 'stroke-width': '0.7' }, wrap);
    } else if (kind === 'sales') {
      // Client lounge + pipeline bar display
      el('ellipse', { cx: -3, cy: 5, rx: 10, ry: 5, fill: '#451a03', stroke: '#fde68a', 'stroke-width': '0.8' }, wrap);
      el('rect', { x: 4, y: -13, width: 12, height: 11, rx: 1.5, fill: '#0f172a', stroke: '#f5b942', 'stroke-width': '0.8' }, wrap);
      el('rect', { x: 6, y: -6, width: 2, height: 3, fill: '#fde68a' }, wrap);
      el('rect', { x: 9, y: -8.5, width: 2, height: 5.5, fill: '#f5b942' }, wrap);
      el('rect', { x: 12, y: -11, width: 2, height: 8, fill: '#34d399' }, wrap);
    } else if (kind === 'finance') {
      // Multi-screen ledger console + vault accent
      el('polygon', { points: '-14,4 0,-3 14,4 0,11', fill: '#1e293b', stroke: '#6ee7b7', 'stroke-width': '0.8' }, wrap);
      el('rect', { x: -11, y: -13, width: 15, height: 9, rx: 1.2, fill: '#064e3b', stroke: '#34d399', 'stroke-width': '0.8' }, wrap);
      el('polyline', { points: '-9,-6 -6,-8 -3,-7 0,-10 2,-9.5', fill: 'none', stroke: '#6ee7b7', 'stroke-width': '1.2' }, wrap);
      // Vault dial box
      el('rect', { x: 6, y: -9, width: 8, height: 10, rx: 1.2, fill: '#334155', stroke: '#94a3b8', 'stroke-width': '0.8' }, wrap);
      el('circle', { cx: 10, cy: -4, r: 2.3, fill: 'none', stroke: '#f5b942', 'stroke-width': '1' }, wrap);
    } else if (kind === 'compliance') {
      // Policy bookcase + review desk with lamp
      el('rect', { x: -13, y: -15, width: 12, height: 14, rx: 1, fill: '#1e293b', stroke: '#94a3b8', 'stroke-width': '0.8' }, wrap);
      [-12, -8, -4].forEach((by) => {
        el('line', { x1: -11, y1: by, x2: -3, y2: by, stroke: '#cbd5e1', 'stroke-width': '1.2' }, wrap);
      });
      el('polygon', { points: '-2,5 8,0 16,5 6,10', fill: '#334155', stroke: '#cbd5e1', 'stroke-width': '0.7' }, wrap);
      el('circle', { cx: 9, cy: -1, r: 2.4, fill: '#34d399', opacity: '0.85' }, wrap);
    } else if (kind === 'training') {
      // Classroom hologram board + learner pods
      el('rect', { x: -13, y: -15, width: 26, height: 9, rx: 1.5, fill: '#1e1b4b', stroke: '#c4b5fd', 'stroke-width': '0.8' }, wrap);
      el('line', { x1: -9, y1: -11.5, x2: 7, y2: -11.5, stroke: '#a78bfa', 'stroke-width': '1.1' }, wrap);
      el('line', { x1: -9, y1: -8.5, x2: 3, y2: -8.5, stroke: '#38bdf8', 'stroke-width': '0.9' }, wrap);
      [[-8, 5], [7, 5]].forEach(([dx, dy]) => {
        el('polygon', { points: `${dx - 5},${dy} ${dx},${dy - 2.5} ${dx + 5},${dy} ${dx},${dy + 2.5}`, fill: '#312e81', stroke: '#c4b5fd', 'stroke-width': '0.6' }, wrap);
      });
    } else if (kind === 'rack') {
      // Operations Center: twin glowing server racks + LED arrays
      [-8, 3].forEach((rx) => {
        el('rect', { x: rx, y: -14, width: 9, height: 22, rx: 1.4, fill: '#0f172a', stroke: '#67e8f9', 'stroke-width': '0.8' }, wrap);
        for (let r = 0; r < 5; r += 1) {
          el('rect', { x: rx + 1.5, y: -11.5 + r * 3.8, width: 6, height: 2.2, rx: 0.4, fill: '#1e293b' }, wrap);
          el('circle', { cx: rx + 2.6, cy: -10.4 + r * 3.8, r: 0.7, fill: r % 2 ? '#34d399' : '#38bdf8' }, wrap);
          el('circle', { cx: rx + 6.2, cy: -10.4 + r * 3.8, r: 0.6, fill: '#67e8f9' }, wrap);
        }
      });
    } else if (kind === 'facilities') {
      // Blueprint drafting table + holographic floorplan grid
      el('polygon', { points: '-15,4 0,-3 15,4 0,11', fill: '#1e3a8a', stroke: '#fcd34d', 'stroke-width': '0.9' }, wrap);
      el('polygon', { points: '-10,3 0,-2 10,3 0,8', fill: 'rgba(56,189,248,0.28)', stroke: '#7dd3fc', 'stroke-width': '0.6', 'stroke-dasharray': '2 1' }, wrap);
      // Miniature holo room prism
      el('polygon', { points: '-4,-3 0,-5 4,-3 0,-1', fill: 'rgba(253,224,71,0.55)', stroke: '#fef08a', 'stroke-width': '0.6' }, wrap);
    } else if (kind === 'support') {
      // Curved helpdesk pods + queue board
      el('path', { d: 'M -13 5 Q 0 -3 13 5 Q 0 11 -13 5 Z', fill: '#1e293b', stroke: '#7dd3fc', 'stroke-width': '0.8' }, wrap);
      el('rect', { x: -9, y: -13, width: 18, height: 8, rx: 1.4, fill: '#0c1220', stroke: '#38bdf8', 'stroke-width': '0.8' }, wrap);
      el('circle', { cx: -5, cy: -9, r: 1.5, fill: '#34d399' }, wrap);
      el('circle', { cx: 0, cy: -9, r: 1.5, fill: '#38bdf8' }, wrap);
      el('circle', { cx: 5, cy: -9, r: 1.5, fill: '#f5b942' }, wrap);
    } else if (kind === 'library') {
      // Dual knowledge bookshelves + reading table
      [-12, 2].forEach((bx) => {
        el('rect', { x: bx, y: -14, width: 10, height: 15, rx: 1, fill: '#1e1b4b', stroke: '#c4b5fd', 'stroke-width': '0.8' }, wrap);
        [-11, -7, -3].forEach((ly) => {
          el('line', { x1: bx + 1.5, y1: ly, x2: bx + 8.5, y2: ly, stroke: '#a78bfa', 'stroke-width': '1.2' }, wrap);
        });
      });
    } else {
      // Default modern cosmic workstation desk
      el('polygon', { points: '-12,4 0,-2 12,4 0,10', fill: '#334155', stroke: '#93c5fd', 'stroke-width': '0.7' }, wrap);
      el('rect', { x: -4, y: -6, width: 8, height: 5, rx: 0.8, fill: '#0f172a', stroke: '#60a5fa', 'stroke-width': '0.7' }, wrap);
    }
  }

  /** Draw clean top-down architectural furniture inside a 2D floorplan room rect. */
  function drawPlanFurniture(g, kind, x, y, w, h) {
    const cx = x + w / 2;
    const cy = y + h / 2;
    const wrap = el('g', { class: 'plan-furniture', opacity: '0.85' }, g);

    if (kind === 'conference') {
      el('ellipse', { cx, cy, rx: Math.min(w * 0.28, 28), ry: Math.min(h * 0.2, 14), fill: 'rgba(59,130,246,0.28)', stroke: '#93c5fd', 'stroke-width': '1' }, wrap);
      el('circle', { cx, cy, r: 4, fill: '#38bdf8', opacity: '0.7' }, wrap);
    } else if (kind === 'workstation') {
      const dw = Math.min(w * 0.52, 46);
      el('rect', { x: cx - dw / 2, y: cy - 8, width: dw, height: 12, rx: 2, fill: 'rgba(15,23,42,0.75)', stroke: '#38bdf8', 'stroke-width': '0.9' }, wrap);
      el('rect', { x: cx - dw / 3, y: cy - 6, width: dw / 3 - 2, height: 4, rx: 0.8, fill: '#38bdf8', opacity: '0.65' }, wrap);
      el('rect', { x: cx + 2, y: cy - 6, width: dw / 3 - 2, height: 4, rx: 0.8, fill: '#34d399', opacity: '0.65' }, wrap);
    } else if (kind === 'rack') {
      for (let i = -1; i <= 1; i += 1) {
        el('rect', { x: cx + i * 12 - 4, y: cy - 10, width: 8, height: 18, rx: 1.5, fill: '#0f172a', stroke: '#67e8f9', 'stroke-width': '0.9' }, wrap);
        el('circle', { cx: cx + i * 12, cy: cy - 5, r: 1.3, fill: '#34d399' }, wrap);
        el('circle', { cx: cx + i * 12, cy: cy + 2, r: 1.3, fill: '#38bdf8' }, wrap);
      }
    } else if (kind === 'campaign') {
      el('polygon', { points: `${cx - 14},${cy} ${cx},${cy - 8} ${cx + 14},${cy} ${cx},${cy + 8}`, fill: 'rgba(56,189,248,0.28)', stroke: '#7dd3fc', 'stroke-width': '0.9' }, wrap);
      el('circle', { cx: cx + 10, cy: cy - 8, r: 3.5, fill: '#38bdf8' }, wrap);
    } else if (kind === 'inspection') {
      el('rect', { x: cx - 18, y: cy - 7, width: 36, height: 14, rx: 3, fill: 'rgba(16,185,129,0.22)', stroke: '#34d399', 'stroke-width': '1' }, wrap);
      el('path', { d: `M ${cx - 5} ${cy} L ${cx - 1} ${cy + 3.5} L ${cx + 6} ${cy - 4}`, fill: 'none', stroke: '#34d399', 'stroke-width': '1.6', 'stroke-linecap': 'round' }, wrap);
    } else if (kind === 'atelier' || kind === 'studio') {
      el('rect', { x: cx - 16, y: cy - 8, width: 32, height: 14, rx: 3, fill: 'rgba(139,92,246,0.24)', stroke: '#d8b4fe', 'stroke-width': '0.9' }, wrap);
      el('circle', { cx: cx - 6, cy: cy - 1, r: 3, fill: '#f472b6', opacity: '0.8' }, wrap);
      el('circle', { cx: cx + 2, cy: cy - 1, r: 3, fill: '#38bdf8', opacity: '0.8' }, wrap);
      el('circle', { cx: cx + 9, cy: cy - 1, r: 2.5, fill: '#34d399', opacity: '0.8' }, wrap);
    } else {
      el('rect', { x: cx - 15, y: cy - 6, width: 30, height: 11, rx: 2.5, fill: 'rgba(15,23,42,0.68)', stroke: '#93c5fd', 'stroke-width': '0.8' }, wrap);
    }
  }

  global.FSWorldFurniture = {
    ROOM_THEMES,
    furnitureKind,
    themeFor,
    drawIsoFurniture,
    drawPlanFurniture,
  };
})(window);
