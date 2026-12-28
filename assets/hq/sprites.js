/* FS-Corporation — Layered SVG Character Sprite Engine.
 * Strict projection of persisted worker identity + sprite config + activity sessions.
 * Never invents sprites: null sprite renders an explicit neutral placeholder silhouette.
 */
(function (global) {
  'use strict';

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const XLINK_NS = 'http://www.w3.org/1999/xlink';

  // Authenticated custom sprite image cache (supports session cookies, /corp-demo proxy, and Bearer tokens)
  const imageCache = new Map(); // cacheKey -> { blobUrl, img, loaded, failed, promise }
  const imageListeners = new Set();
  let authHeadersProvider = () => {
    try {
      return typeof global.headers === 'object' && global.headers ? global.headers : {};
    } catch (_) {
      return {};
    }
  };

  function setAuthHeadersProvider(fn) {
    if (typeof fn === 'function') authHeadersProvider = fn;
  }

  function subscribeImageLoad(cb) {
    if (typeof cb !== 'function') return () => {};
    imageListeners.add(cb);
    return () => imageListeners.delete(cb);
  }

  function notifyImageLoad(cacheKey, entry) {
    imageListeners.forEach((cb) => {
      try { cb(cacheKey, entry); } catch (_) { /* ignore listener errors */ }
    });
  }

  function resolveApiUrl(url) {
    const raw = String(url || '').trim();
    if (!raw) return '';
    if (/^(blob:|data:|https?:)/.test(raw)) return raw;
    // Respect reverse-proxy prefix like /corp-demo/desk -> /corp-demo/api/v1/...
    const p = (global.location && global.location.pathname) || '';
    const idx = p.indexOf('/desk');
    const prefix = idx > 0 ? p.slice(0, idx) : '';
    if (prefix && raw.startsWith('/') && !raw.startsWith(prefix + '/')) {
      return prefix + raw;
    }
    return raw;
  }

  function getCustomSpriteEntry(customImage) {
    if (!customImage || !customImage.url) return null;
    const url = resolveApiUrl(customImage.url);
    const cacheKey = customImage.sha256 ? `${url}#${customImage.sha256}` : url;
    let entry = imageCache.get(cacheKey);
    if (entry) return entry;

    entry = { blobUrl: null, img: null, loaded: false, failed: false, promise: null, url };
    imageCache.set(cacheKey, entry);

    // Direct data:/blob: URLs (e.g. live upload preview) need no network fetch
    if (/^(data:|blob:)/.test(url)) {
      entry.blobUrl = url;
      const im = new Image();
      im.onload = () => {
        entry.loaded = true;
        entry.img = im;
        notifyImageLoad(cacheKey, entry);
      };
      im.onerror = () => { entry.failed = true; };
      im.src = url;
      entry.img = im;
      entry.promise = Promise.resolve(entry);
      return entry;
    }

    let hdrs = {};
    try { hdrs = Object.assign({}, authHeadersProvider() || {}); } catch (_) { hdrs = {}; }
    entry.promise = fetch(url, { credentials: 'same-origin', headers: hdrs })
      .then((res) => {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.blob();
      })
      .then((blob) => {
        const blobUrl = URL.createObjectURL(blob);
        entry.blobUrl = blobUrl;
        return new Promise((resolve) => {
          const im = new Image();
          im.onload = () => {
            entry.img = im;
            entry.loaded = true;
            notifyImageLoad(cacheKey, entry);
            resolve(entry);
          };
          im.onerror = () => {
            entry.failed = true;
            resolve(entry);
          };
          im.src = blobUrl;
        });
      })
      .catch(() => {
        entry.failed = true;
        // Allow retry on subsequent sign-in if previously failed with 401
        setTimeout(() => {
          if (imageCache.get(cacheKey) === entry && entry.failed) imageCache.delete(cacheKey);
        }, 4000);
        return entry;
      });
    return entry;
  }

  let clipSeq = 0;
  function attachCustomSpriteImage(parentG, customImage, rect, radius, fallbackGroup) {
    const entry = getCustomSpriteEntry(customImage);
    if (!entry || entry.failed) return false;
    const clipId = 'hq-csp-' + (++clipSeq);
    const defs = el('defs', {}, parentG);
    const cp = el('clipPath', { id: clipId }, defs);
    el('rect', { x: rect.x, y: rect.y, width: rect.w, height: rect.h, rx: radius || 6 }, cp);

    const imgEl = el('image', {
      x: rect.x,
      y: rect.y,
      width: rect.w,
      height: rect.h,
      preserveAspectRatio: 'xMidYMid meet',
      'clip-path': `url(#${clipId})`,
      class: 'hq-custom-sprite-img',
    }, parentG);

    const applyHref = (href) => {
      if (!href) return;
      imgEl.setAttribute('href', href);
      try { imgEl.setAttributeNS(XLINK_NS, 'href', href); } catch (_) { /* SVG2 href is enough */ }
      if (fallbackGroup) fallbackGroup.setAttribute('opacity', '0');
    };

    if (entry.blobUrl && entry.loaded) {
      applyHref(entry.blobUrl);
    } else if (entry.promise) {
      entry.promise.then((res) => {
        if (res && res.blobUrl && !res.failed) applyHref(res.blobUrl);
      });
    }
    return true;
  }

  const PALETTES = {
    lagoon: { primary: "#0891b2", secondary: "#155e75", highlight: "#a5f3fc", trim: "#083344", accent: "#22d3ee", glow: "rgba(147,197,253,.45)" },
    orchid: { primary: "#c026d3", secondary: "#86198f", highlight: "#f5d0fe", trim: "#4a044e", accent: "#e879f9", glow: "rgba(147,197,253,.45)" },
    copper: { primary: "#ea580c", secondary: "#9a3412", highlight: "#fed7aa", trim: "#431407", accent: "#fb923c", glow: "rgba(147,197,253,.45)" },
    aurora: {
      primary: '#10b981',
      secondary: '#047857',
      highlight: '#6ee7b7',
      trim: '#064e3b',
      glow: 'rgba(52, 211, 153, 0.55)',
      accent: '#34d399',
    },
    cosmic: {
      primary: '#3b82f6',
      secondary: '#1d4ed8',
      highlight: '#93c5fd',
      trim: '#172554',
      glow: 'rgba(59, 130, 246, 0.55)',
      accent: '#60a5fa',
    },
    ultraviolet: {
      primary: '#8b5cf6',
      secondary: '#6d28d9',
      highlight: '#d8b4fe',
      trim: '#3b0764',
      glow: 'rgba(139, 92, 246, 0.55)',
      accent: '#a78bfa',
    },
    neutral: {
      primary: '#64748b',
      secondary: '#475569',
      highlight: '#cbd5e1',
      trim: '#1e293b',
      glow: 'rgba(148, 163, 184, 0.4)',
      accent: '#94a3b8',
    },
    amber: {
      primary: '#f59e0b',
      secondary: '#b45309',
      highlight: '#fde68a',
      trim: '#451a03',
      glow: 'rgba(245, 185, 66, 0.55)',
      accent: '#fbbf24',
    },
    crimson: {
      primary: '#f43f5e',
      secondary: '#be123c',
      highlight: '#fda4af',
      trim: '#4c0519',
      glow: 'rgba(244, 63, 94, 0.55)',
      accent: '#fb7185',
    },
  };

  const ACTIVITY_STYLES = {
    work: { color: '#38bdf8', label: 'Working', glyph: 'code' },
    review: { color: '#34d399', label: 'QC Review', glyph: 'check' },
    meeting: { color: '#a78bfa', label: 'Meeting', glyph: 'sync' },
    cross_department: { color: '#22d3ee', label: 'Cross-dept', glyph: 'link' },
    context_request: { color: '#f5b942', label: 'Needs owner', glyph: 'alert' },
  };

  const HEAD_TONES = [
    { face: '#f3d5c0', shade: '#d4a98e', hair: '#1e293b' },
    { face: '#e7bc98', shade: '#c5926b', hair: '#312e81' },
    { face: '#c99774', shade: '#a27150', hair: '#18181b' },
    { face: '#9c6b4f', shade: '#784c35', hair: '#0f172a' },
    { face: '#dce7f7', shade: '#a9bddb', hair: '#334155' },
  ];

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

  function hashString(str) {
    let h = 2166136261;
    const s = String(str || 'worker');
    for (let i = 0; i < s.length; i += 1) {
      h ^= s.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return Math.abs(h);
  }

  function initialsOf(name) {
    const parts = String(name || '?').trim().split(/\s+/).filter(Boolean);
    if (!parts.length) return '?';
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }

  function normalizeAccessories(accessories) {
    const out = { eyewear: [], headwear: [], badge: [] };
    if (!accessories) return out;
    if (Array.isArray(accessories)) {
      accessories.forEach((v) => {
        if (['glasses', 'visor', 'monocle', 'safety-goggles'].includes(v)) out.eyewear.push(v);
        else if (['headset', 'cap', 'beanie', 'beret', 'hardhat', 'fedora'].includes(v)) out.headwear.push(v);
        else out.badge.push(v);
      });
      return out;
    }
    if (typeof accessories === 'object') {
      Object.keys(accessories).forEach((layer) => {
        const val = accessories[layer];
        const list = Array.isArray(val) ? val : (val ? [val] : []);
        if (!out[layer]) out[layer] = [];
        list.forEach((v) => { if (v) out[layer].push(String(v)); });
      });
    }
    return out;
  }

  function resolvePalette(sprite) {
    const name = (sprite && sprite.palette) || 'cosmic';
    return PALETTES[name] || PALETTES.cosmic;
  }

  function drawBody(g, bodyType, pal) {
    const type = bodyType || 'round';
    if (type === 'tailored') {
      // Structured executive blazer + crisp lapels + tie
      el('path', {
        d: 'M -11 16 L -13 4 C -13 -2 -8 -5 0 -5 C 8 -5 13 -2 13 4 L 11 16 Z',
        fill: pal.secondary,
        stroke: pal.highlight,
        'stroke-width': '1',
      }, g);
      // Inner shirt V
      el('polygon', { points: '-4,-4 4,-4 0,6', fill: '#e8eef8' }, g);
      // Tie
      el('polygon', { points: '-1.3,-3 1.3,-3 2,6 0,9 -2,6', fill: pal.accent }, g);
      // Lapels
      el('path', { d: 'M -5 -4 L -1 6 L -7 4 Z M 5 -4 L 1 6 L 7 4 Z', fill: pal.primary }, g);
    } else if (type === 'square') {
      // Structured utility jacket with shoulder accents
      el('rect', {
        x: -12, y: -5, width: 24, height: 21, rx: 4,
        fill: pal.primary,
        stroke: pal.highlight,
        'stroke-width': '1',
      }, g);
      el('rect', { x: -12, y: -5, width: 24, height: 4, rx: 2, fill: pal.secondary }, g);
      el('line', { x1: 0, y1: -1, x2: 0, y2: 16, stroke: pal.trim, 'stroke-width': '1.2' }, g);
      el('rect', { x: -9, y: 4, width: 5, height: 4, rx: 1, fill: pal.secondary }, g);
      el('rect', { x: 4, y: 4, width: 5, height: 4, rx: 1, fill: pal.secondary }, g);
    } else if (type === 'varsity') {
      el('rect', { x:-12, y:-5, width:24, height:21, rx:4, fill:pal.primary, stroke:pal.highlight }, g);
      el('path', {d:'M-10 0 L-10 12 M10 0 L10 12 M-8 13 H8', stroke:pal.highlight, 'stroke-width':3}, g);
      el('path', {d:'M-5 -4 L0 0 L5 -4 M0 0 V16', stroke:pal.trim, fill:'none'}, g);
    } else if (type === 'hoodie') {
      // Tech studio hoodie with collar & kangaroo pocket
      el('path', {
        d: 'M -12 16 L -12 3 C -12 -3 -7 -6 0 -6 C 7 -6 12 -3 12 3 L 12 16 Z',
        fill: pal.primary,
        stroke: pal.highlight,
        'stroke-width': '1',
      }, g);
      el('path', {
        d: 'M -7 -4 Q 0 1 7 -4',
        fill: 'none', stroke: pal.highlight, 'stroke-width': '1.5',
      }, g);
      el('line', { x1: -2.5, y1: -2, x2: -2.5, y2: 4, stroke: '#e8eef8', 'stroke-width': '0.9' }, g);
      el('line', { x1: 2.5, y1: -2, x2: 2.5, y2: 4, stroke: '#e8eef8', 'stroke-width': '0.9' }, g);
      el('path', {
        d: 'M -7 8 L 7 8 L 9 14 L -9 14 Z',
        fill: pal.secondary, opacity: '0.85',
      }, g);
    } else if (type === 'labcoat') {
      // Crisp white/ice lab coat over colored shirt
      el('path', {
        d: 'M -12 16 L -12 3 C -12 -3 -7 -5 0 -5 C 7 -5 12 -3 12 3 L 12 16 Z',
        fill: '#e2e8f0',
        stroke: pal.highlight,
        'stroke-width': '1',
      }, g);
      el('polygon', { points: '-4,-5 4,-5 3,16 -3,16', fill: pal.primary }, g);
      el('path', { d: 'M -5 -5 L -2 5 L -7 4 Z M 5 -5 L 2 5 L 7 4 Z', fill: '#f8fafc' }, g);
      el('rect', { x: 5, y: 3, width: 4, height: 5, rx: 0.8, fill: '#cbd5e1', stroke: pal.secondary, 'stroke-width': '0.6' }, g);
    } else if (type === 'smock') {
      // Creative artist smock/apron over inner studio top
      el('path', {
        d: 'M -12 16 L -12 3 C -12 -3 -7 -5 0 -5 C 7 -5 12 -3 12 3 L 12 16 Z',
        fill: pal.secondary,
        stroke: pal.highlight,
        'stroke-width': '1',
      }, g);
      el('path', {
        d: 'M -8 -2 L 8 -2 L 10 16 L -10 16 Z',
        fill: pal.primary,
      }, g);
      el('line', { x1: -6, y1: -5, x2: -6, y2: -1, stroke: pal.highlight, 'stroke-width': '1.6' }, g);
      el('line', { x1: 6, y1: -5, x2: 6, y2: -1, stroke: pal.highlight, 'stroke-width': '1.6' }, g);
      // Paint/stylus accent
      el('line', { x1: 3, y1: 4, x2: 7, y2: 11, stroke: '#fde68a', 'stroke-width': '1.3', 'stroke-linecap': 'round' }, g);
      el('line', { x1: 5, y1: 4, x2: 8, y2: 10, stroke: '#38bdf8', 'stroke-width': '1.1', 'stroke-linecap': 'round' }, g);
    } else {
      // 'round' — sleek cosmic tunic
      el('path', {
        d: 'M -11 16 C -13 10 -13 1 -10 -3 C -7 -6 7 -6 10 -3 C 13 1 13 10 11 16 Z',
        fill: pal.primary,
        stroke: pal.highlight,
        'stroke-width': '1',
      }, g);
      el('path', {
        d: 'M -6 -4 Q 0 1 6 -4',
        fill: 'none', stroke: pal.highlight, 'stroke-width': '1.4',
      }, g);
      el('path', {
        d: 'M -7 5 Q 0 8 7 5',
        fill: 'none', stroke: pal.secondary, 'stroke-width': '1.2',
      }, g);
    }
  }

  function drawEyewear(g, items) {
    items.forEach((item) => {
      if (item === 'glasses') {
        el('rect', { x: -7.5, y: -16.5, width: 6, height: 4.2, rx: 1.4, fill: 'rgba(147,197,253,0.22)', stroke: '#e8eef8', 'stroke-width': '1.1' }, g);
        el('rect', { x: 1.5, y: -16.5, width: 6, height: 4.2, rx: 1.4, fill: 'rgba(147,197,253,0.22)', stroke: '#e8eef8', 'stroke-width': '1.1' }, g);
        el('line', { x1: -1.5, y1: -14.5, x2: 1.5, y2: -14.5, stroke: '#e8eef8', 'stroke-width': '1' }, g);
      } else if (item === 'visor') {
        el('rect', {
          x: -9, y: -17.2, width: 18, height: 5.2, rx: 2.4,
          fill: 'rgba(56, 189, 248, 0.55)', stroke: '#bae6fd', 'stroke-width': '1.1',
        }, g);
        el('line', { x1: -6, y1: -15.4, x2: 5, y2: -15.4, stroke: '#ffffff', 'stroke-width': '0.8', opacity: '0.7' }, g);
      } else if (item === 'monocle') {
        el('circle', { cx: 4.2, cy: -14.4, r: 3.1, fill: 'rgba(253,230,138,0.18)', stroke: '#f5b942', 'stroke-width': '1.1' }, g);
        el('path', { d: 'M 7.2 -13.5 Q 9 -9 7.5 -5', fill: 'none', stroke: '#f5b942', 'stroke-width': '0.7', 'stroke-dasharray': '1.2 1' }, g);
      } else if (item === 'safety-goggles') {
        el('rect', { x: -8.5, y: -17.2, width: 17, height: 5.4, rx: 2.2, fill: 'rgba(52,211,153,0.26)', stroke: '#94a3b8', 'stroke-width': '1.3' }, g);
        el('line', { x1: 0, y1: -17, x2: 0, y2: -12, stroke: '#94a3b8', 'stroke-width': '1' }, g);
      }
    });
  }

  function drawHeadwear(g, items, pal) {
    items.forEach((item) => {
      if (item === 'headset') {
        el('path', { d: 'M -10 -15 C -10 -25 10 -25 10 -15', fill: 'none', stroke: '#cbd5e1', 'stroke-width': '1.8' }, g);
        el('rect', { x: -11.5, y: -17.5, width: 3, height: 6, rx: 1.4, fill: '#334155', stroke: pal.highlight, 'stroke-width': '0.8' }, g);
        el('rect', { x: 8.5, y: -17.5, width: 3, height: 6, rx: 1.4, fill: '#334155', stroke: pal.highlight, 'stroke-width': '0.8' }, g);
        el('path', { d: 'M 9.5 -12 Q 6 -9 2 -9.5', fill: 'none', stroke: '#cbd5e1', 'stroke-width': '1' }, g);
        el('circle', { cx: 1.6, cy: -9.5, r: 1.2, fill: '#34d399' }, g);
      } else if (item === 'cap') {
        el('path', { d: 'M -10 -18 C -10 -25 10 -25 10 -18 Z', fill: pal.primary, stroke: pal.highlight, 'stroke-width': '0.9' }, g);
        el('path', { d: 'M -11 -18 L 13 -17.5 C 12 -15.8 -6 -16 -11 -18 Z', fill: pal.secondary }, g);
      } else if (item === 'beanie') {
        el('path', { d: 'M -9.8 -17 C -9.8 -26 9.8 -26 9.8 -17 Z', fill: pal.primary, stroke: pal.highlight, 'stroke-width': '0.9' }, g);
        el('rect', { x: -10.2, y: -19, width: 20.4, height: 3.4, rx: 1.5, fill: pal.secondary }, g);
        el('circle', { cx: 0, cy: -25.2, r: 2.2, fill: pal.highlight }, g);
      } else if (item === 'fedora') {
        el('path',{ d:'M-9 -18 L-7 -26 L0 -24 L7 -26 L9 -18Z', fill:pal.trim, stroke:pal.highlight },g);
        el('rect',{x:-13,y:-20,width:26,height:3,rx:1,fill:pal.accent},g);
      } else if (item === 'beret') {
        el('ellipse', { cx: -1, cy: -21.5, rx: 11.5, ry: 4.2, fill: pal.primary, stroke: pal.highlight, 'stroke-width': '0.9', transform: 'rotate(-8 -1 -21.5)' }, g);
        el('line', { x1: -1, y1: -25.5, x2: -2.2, y2: -27, stroke: pal.highlight, 'stroke-width': '1.2', 'stroke-linecap': 'round' }, g);
      } else if (item === 'hardhat') {
        el('path', { d: 'M -10.5 -18 C -10.5 -26.5 10.5 -26.5 10.5 -18 Z', fill: '#f5b942', stroke: '#fef08a', 'stroke-width': '0.9' }, g);
        el('rect', { x: -12, y: -19, width: 24, height: 2.6, rx: 1.2, fill: '#d97706' }, g);
        el('rect', { x: -2.5, y: -23.5, width: 5, height: 3, rx: 0.8, fill: '#e0f2fe', stroke: '#38bdf8', 'stroke-width': '0.6' }, g);
      }
    });
  }

  function drawBadges(g, items) {
    items.forEach((item, idx) => {
      const bx = 6.5;
      const by = 1.5 + idx * 5.5;
      if (item === 'executive') {
        el('polygon', {
          points: `${bx},${by - 3} ${bx + 2.8},${by + 1.8} ${bx - 2.8},${by + 1.8}`,
          fill: '#f5b942', stroke: '#fef08a', 'stroke-width': '0.6',
        }, g);
        el('circle', { cx: bx, cy: by + 0.5, r: 1, fill: '#ffffff' }, g);
      } else if (item === 'qc-shield') {
        el('path', {
          d: `M ${bx} ${by - 3} L ${bx + 3} ${by - 1.5} L ${bx + 2.2} ${by + 2.2} L ${bx} ${by + 3.5} L ${bx - 2.2} ${by + 2.2} L ${bx - 3} ${by - 1.5} Z`,
          fill: '#10b981', stroke: '#a7f3d0', 'stroke-width': '0.6',
        }, g);
      } else if (item === 'hr-star') {
        el('circle', { cx: bx, cy: by, r: 2.8, fill: '#8b5cf6', stroke: '#e9d5ff', 'stroke-width': '0.6' }, g);
        el('circle', { cx: bx, cy: by, r: 1, fill: '#ffffff' }, g);
      } else if (item === 'architect') {
        el('rect', { x: bx - 2.5, y: by - 2.5, width: 5, height: 5, rx: 1, fill: '#38bdf8', stroke: '#e0f2fe', 'stroke-width': '0.6' }, g);
        el('line', { x1: bx - 1.5, y1: by + 1.5, x2: bx + 1.5, y2: by - 1.5, stroke: '#0c1220', 'stroke-width': '0.8' }, g);
      } else if (item === 'lead') {
        el('path', {
          d: `M ${bx - 2.6} ${by + 1} L ${bx} ${by - 2} L ${bx + 2.6} ${by + 1}`,
          fill: 'none', stroke: '#f5b942', 'stroke-width': '1.4', 'stroke-linecap': 'round',
        }, g);
      } else {
        // spark or generic
        el('path', {
          d: `M ${bx} ${by - 3} L ${bx + 1} ${by - 0.8} L ${bx + 3} ${by} L ${bx + 1} ${by + 0.8} L ${bx} ${by + 3} L ${bx - 1} ${by + 0.8} L ${bx - 3} ${by} L ${bx - 1} ${by - 0.8} Z`,
          fill: '#d8b4fe', stroke: '#ffffff', 'stroke-width': '0.4',
        }, g);
      }
    });
  }

  function drawActivityAura(g, activityKind, reducedMotion) {
    const info = ACTIVITY_STYLES[activityKind];
    if (!info) return;
    const aura = el('g', { class: 'hq-sprite-aura' + (reducedMotion ? '' : ' hq-aura-live') }, g);
    // Floor halo
    el('ellipse', {
      cx: 0, cy: 17.5, rx: 15, ry: 6,
      fill: 'none', stroke: info.color, 'stroke-width': '1.5',
      'stroke-dasharray': activityKind === 'review' ? '3 2' : null,
      opacity: '0.88',
    }, aura);
    // Overhead status glyph pill
    const pillY = -33;
    el('circle', {
      cx: 0, cy: pillY, r: 5.5,
      fill: '#0c1220', stroke: info.color, 'stroke-width': '1.3',
    }, aura);
    if (info.glyph === 'alert') {
      el('line', { x1: 0, y1: pillY - 2.6, x2: 0, y2: pillY + 0.6, stroke: info.color, 'stroke-width': '1.5', 'stroke-linecap': 'round' }, aura);
      el('circle', { cx: 0, cy: pillY + 2.5, r: 0.9, fill: info.color }, aura);
    } else if (info.glyph === 'check') {
      el('path', { d: `M -2.5 ${pillY} L -0.5 ${pillY + 2} L 2.8 ${pillY - 2}`, fill: 'none', stroke: info.color, 'stroke-width': '1.4', 'stroke-linecap': 'round' }, aura);
    } else if (info.glyph === 'code') {
      el('path', { d: `M -2.4 ${pillY - 1.5} L -0.4 ${pillY} L -2.4 ${pillY + 1.5} M 0.8 ${pillY + 1.5} L 2.8 ${pillY + 1.5}`, fill: 'none', stroke: info.color, 'stroke-width': '1.2', 'stroke-linecap': 'round' }, aura);
    } else {
      el('circle', { cx: -1.7, cy: pillY, r: 1.1, fill: info.color }, aura);
      el('circle', { cx: 1.7, cy: pillY, r: 1.1, fill: info.color }, aura);
    }
  }

  /**
   * Build an SVG <g> representing a persisted worker at (0, 0) center.
   * Coordinates span roughly x: [-16, 16], y: [-38, 22].
   */
  function createSpriteGroup(worker, opts) {
    const options = opts || {};
    const scale = options.scale || 1;
    const activityKind = options.activityKind || null;
    const reducedMotion = !!options.reducedMotion;
    const showNameplate = !!options.showNameplate;

    const root = el('g', {
      class: 'hq-worker-sprite' + (worker && worker.sprite ? ' has-sprite' : ' is-placeholder'),
      transform: `translate(${options.x || 0}, ${options.y || 0}) scale(${scale})`,
    });

    // Ground shadow
    el('ellipse', {
      cx: 0, cy: 17.5, rx: 11.5, ry: 4.5,
      fill: 'rgba(2, 6, 23, 0.55)',
    }, root);

    if (activityKind) {
      drawActivityAura(root, activityKind, reducedMotion);
    }

    const animWrap = el('g', {
      class: 'hq-sprite-figure' + (reducedMotion ? '' : (activityKind ? ' hq-sprite-active' : ' hq-sprite-idle')),
    }, root);

    const sprite = worker && worker.sprite ? worker.sprite : null;
    const name = (worker && (worker.display_name || worker.employee_id)) || 'Worker';
    const customImg = sprite && sprite.custom_image && sprite.custom_image.url ? sprite.custom_image : null;

    if (!sprite) {
      // Honest neutral placeholder silhouette — never pretends a sprite is configured
      el('path', {
        d: 'M -10 16 C -11 6 -10 -3 0 -4 C 10 -3 11 6 10 16 Z',
        fill: 'rgba(100, 116, 139, 0.32)',
        stroke: '#94a3b8',
        'stroke-width': '1.2',
        'stroke-dasharray': '2.5 2',
      }, animWrap);
      el('circle', {
        cx: 0, cy: -13.5, r: 8.5,
        fill: 'rgba(100, 116, 139, 0.32)',
        stroke: '#94a3b8',
        'stroke-width': '1.2',
        'stroke-dasharray': '2.5 2',
      }, animWrap);
      const txt = el('text', {
        x: 0, y: -11,
        'text-anchor': 'middle',
        fill: '#cbd5e1',
        'font-size': '6.5',
        'font-weight': '600',
        'font-family': 'Manrope, system-ui, sans-serif',
      }, animWrap);
      txt.textContent = initialsOf(name);
    } else {
      const pal = resolvePalette(sprite);
      const fallbackLayer = el('g', {}, animWrap);
      const tone = HEAD_TONES[hashString(worker.employee_id || name) % HEAD_TONES.length];
      const acc = normalizeAccessories(sprite.accessories);

      // Subtle back glow matching palette
      el('circle', { cx: 0, cy: -4, r: 16, fill: pal.glow, opacity: '0.2' }, animWrap);

      // Body layer
      drawBody(fallbackLayer, sprite.body, pal);

      // Neck
      el('rect', { x: -2.4, y: -7.2, width: 4.8, height: 3.4, rx: 1, fill: tone.shade }, fallbackLayer);

      // Head base
      el('circle', {
        cx: 0, cy: -14, r: 8.8,
        fill: tone.face,
        stroke: pal.highlight,
        'stroke-width': '0.9',
      }, fallbackLayer);

      // Hair crown (only when not covered by full helmet/beanie/cap)
      const covered = acc.headwear.some((h) => ['cap', 'beanie', 'hardhat'].includes(h));
      if (!covered) {
        el('path', {
          d: 'M -8.6 -15.5 C -8.6 -23.5 8.6 -23.5 8.6 -15.5 C 5 -19 -5 -19 -8.6 -15.5 Z',
          fill: tone.hair,
        }, fallbackLayer);
      }

      // Eyes & expression
      const eyes = el('g', { class: reducedMotion ? '' : 'hq-eye-blink' }, fallbackLayer);
      el('circle', { cx: -3.1, cy: -14.2, r: 1.25, fill: '#0f172a' }, eyes);
      el('circle', { cx: 3.1, cy: -14.2, r: 1.25, fill: '#0f172a' }, eyes);
      el('circle', { cx: -2.7, cy: -14.6, r: 0.42, fill: '#ffffff' }, eyes);
      el('circle', { cx: 3.5, cy: -14.6, r: 0.42, fill: '#ffffff' }, eyes);

      // Subtle mouth
      el('path', {
        d: activityKind === 'context_request' ? 'M -2 -10 Q 0 -11 2 -10' : 'M -2.4 -10.5 Q 0 -8.8 2.4 -10.5',
        fill: 'none', stroke: tone.shade, 'stroke-width': '1', 'stroke-linecap': 'round',
      }, fallbackLayer);

      // Accessory layers
      drawEyewear(fallbackLayer, acc.eyewear);
      drawHeadwear(fallbackLayer, acc.headwear, pal);
      drawBadges(fallbackLayer, acc.badge);

      // Custom uploaded PNG/WebP/JPEG sprite image (seamlessly replaces layered SVG once loaded)
      if (customImg) {
        attachCustomSpriteImage(animWrap, customImg, { x: -16, y: -26, w: 32, h: 43 }, 5, fallbackLayer);
      }
    }

    if (showNameplate) {
      const shortName = String(name).length > 12 ? String(name).slice(0, 11) + '…' : String(name);
      const pw = Math.max(26, shortName.length * 4.2 + 8);
      el('rect', {
        x: -pw / 2, y: 19.5, width: pw, height: 10.5, rx: 5,
        fill: 'rgba(7, 11, 20, 0.85)',
        stroke: sprite ? resolvePalette(sprite).highlight : '#64748b',
        'stroke-width': '0.6',
      }, root);
      const label = el('text', {
        x: 0, y: 26.8,
        'text-anchor': 'middle',
        fill: '#e8eef8',
        'font-size': '6',
        'font-weight': '600',
        'font-family': 'Manrope, system-ui, sans-serif',
      }, root);
      label.textContent = shortName;
    }

    return root;
  }

  /**
   * Render a standalone high-res SVG portrait (for Worker Card & Sprite Studio).
   */
  function renderPortraitSvg(worker, opts) {
    const options = opts || {};
    const size = options.size || 128;
    const svg = el('svg', {
      viewBox: '-30 -40 60 72',
      width: size,
      height: Math.round(size * 1.15),
      class: 'hq-portrait-svg',
      role: 'img',
      'aria-label': (worker && worker.display_name ? worker.display_name : 'Worker')
        + (worker && worker.sprite ? ' sprite portrait' : ' neutral placeholder'),
    });

    const pal = worker && worker.sprite ? resolvePalette(worker.sprite) : PALETTES.neutral;
    // Cosmic portrait backdrop card
    el('rect', {
      x: -28, y: -38, width: 56, height: 68, rx: 10,
      fill: '#0c1220', stroke: pal.highlight, 'stroke-width': '0.9', opacity: '0.92',
    }, svg);
    // Subtle constellation dots in portrait backdrop
    [[-20, -30], [18, -28], [-19, 10], [21, 14]].forEach(([sx, sy]) => {
      el('circle', { cx: sx, cy: sy, r: 0.9, fill: pal.highlight, opacity: '0.45' }, svg);
    });

    const customImg = worker && worker.sprite && worker.sprite.custom_image && worker.sprite.custom_image.url
      ? worker.sprite.custom_image
      : null;

    if (customImg) {
      const fallbackGroup = createSpriteGroup(worker, {
        x: 0,
        y: 2,
        scale: 1.25,
        activityKind: options.activityKind || null,
        reducedMotion: !!options.reducedMotion,
        showNameplate: false,
      });
      svg.appendChild(fallbackGroup);
      attachCustomSpriteImage(svg, customImg, { x: -26, y: -36, w: 52, h: 64 }, 8, fallbackGroup);
      return svg;
    }

    const group = createSpriteGroup(worker, {
      x: 0,
      y: 2,
      scale: 1.25,
      activityKind: options.activityKind || null,
      reducedMotion: !!options.reducedMotion,
      showNameplate: false,
    });
    svg.appendChild(group);
    return svg;
  }

  global.FSWorldSprites = {
    PALETTES,
    ACTIVITY_STYLES,
    createSpriteGroup,
    renderPortraitSvg,
    normalizeAccessories,
    resolvePalette,
    initialsOf,
    setAuthHeadersProvider,
    getCustomSpriteEntry,
    subscribeImageLoad,
  };
})(window);
