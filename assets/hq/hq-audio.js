/* FS-Corporation — 3D Campus Audio Engine & Real-Time Multi-Voice Employee Speech (ADR-092).
 *
 * - Procedural Web Audio API worker action SFX (footsteps, typing, meeting chimes, deliverables,
 *   QC passes, hiring fanfare, direct chat pops, alerts, UI taps) — zero external media dependencies.
 * - Distinct per-employee voice casting using system SpeechSynthesis voices + natural pitch/rate
 *   signatures so every employee speaks in their own recognizable voice during live Boardroom
 *   conversations and direct 3D employee interactions.
 * - Strict projection of confirmed events & actions only; never invents operational state.
 */
(function (global) {
  'use strict';

  const STORAGE_KEYS = {
    muted: 'fscorp.hqAudio.muted',
    sfx: 'fscorp.hqAudio.sfx',
    voice: 'fscorp.hqAudio.voice',
    volume: 'fscorp.hqAudio.volume',
    customVoices: 'fscorp.hqAudio.customVoices',
  };

  // Filter out novelty / robotic OS voices so employees always sound natural & professional
  const NOVELTY_VOICE_RE = /\b(albert|bad news|bahh|bells|boing|bubbles|cellos|eddy|flo|good news|grandma|grandpa|jester|junior|kathy|organ|ralph|reed|rocko|sandy|shelley|superstar|trinoids|whisper|wobble|zarvox)\b/i;

  const FEMALE_VOICE_HINTS = /\b(samantha|karen|moira|tessa|ava|allison|zoe|nicky|victoria|kate|serena|fiona|veena|susan|zira|jenny|aria|hazel|libby|sonia|natasha|michelle|ana|clara|female|woman|emma|amy|joanna|salli|kimberly|kendra|ivy|sara|elena|maya)\b/i;
  const MALE_VOICE_HINTS = /\b(daniel|alex|aaron|evan|nathan|rishi|oliver|arthur|gordon|lee|tom|fred|david|mark|guy|george|ryan|eric|christopher|roger|steffan|brian|matthew|joey|justin|male|man|marcus|liam|noah|lucas)\b/i;

  const FEMALE_FIRST_NAMES = new Set([
    'nadia', 'priya', 'renata', 'elena', 'maya', 'sofia', 'clara', 'amara', 'hannah', 'chloe',
    'zoe', 'ava', 'sara', 'sarah', 'emily', 'olivia', 'mia', 'aria', 'rachel', 'naomi', 'iris',
    'leila', 'ananya', 'mei', 'yuki', 'freya', 'astrid', 'carmen', 'lucia', 'tessa', 'lauren',
    'grace', 'audrey', 'vera', 'simone', 'linnea', 'keiko', 'aisha', 'fatima', 'diana', 'kate',
    'katherine', 'elizabeth', 'natalie', 'rebecca', 'victoria', 'julia', 'laura', 'helen',
  ]);
  const MALE_FIRST_NAMES = new Set([
    'marcus', 'david', 'liam', 'omar', 'kenji', 'daniel', 'alex', 'nathan', 'aaron', 'evan',
    'lucas', 'noah', 'ethan', 'mateo', 'arjun', 'devon', 'tariq', 'julian', 'samuel', 'gabriel',
    'isaac', 'leo', 'henry', 'owen', 'victor', 'adrian', 'sebastian', 'miles', 'felix', 'roman',
    'darius', 'malcolm', 'rafael', 'tomas', 'henrik', 'soren', 'hiroshi', 'raj', 'benjamin',
    'andrew', 'michael', 'james', 'robert', 'william', 'thomas', 'christopher', 'charles',
  ]);

  const COOLDOWNS_MS = {
    footstep: 300,
    typing: 1650,
    seat_arrive: 450,
    meeting_chime: 600,
    meeting_end: 600,
    deliverable: 450,
    qc_pass: 450,
    hire_fanfare: 700,
    chat_pop: 240,
    alert_warn: 900,
    ui_click: 120,
  };

  function hashString(str) {
    let h = 2166136261 >>> 0;
    const s = String(str || '');
    for (let i = 0; i < s.length; i++) {
      h ^= s.charCodeAt(i);
      h = Math.imul(h, 16777619) >>> 0;
    }
    return h >>> 0;
  }

  function readBool(key, fallback) {
    try {
      const v = localStorage.getItem(key);
      if (v === '1' || v === 'true') return true;
      if (v === '0' || v === 'false') return false;
    } catch (_) {}
    return fallback;
  }

  function readNum(key, fallback) {
    try {
      const v = parseFloat(localStorage.getItem(key));
      if (!Number.isNaN(v)) return v;
    } catch (_) {}
    return fallback;
  }

  function readJson(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed === 'object') return parsed;
      }
    } catch (_) {}
    return fallback;
  }

  function saveStorage(key, value) {
    try {
      localStorage.setItem(key, String(value));
    } catch (_) {}
  }

  function cleanTextForSpeech(raw) {
    let s = String(raw || '');
    // Strip code blocks, markdown markers, links, raw hashes
    s = s.replace(/```[\s\S]*?```/g, ' code snippet. ');
    s = s.replace(/`([^`]+)`/g, '$1');
    s = s.replace(/\[([^\]]+)\]\([^)]+\)/g, '$1');
    s = s.replace(/[#*_~>|]+/g, ' ');
    s = s.replace(/\b[0-9a-f]{24,64}\b/gi, '');
    s = s.replace(/\s+/g, ' ').trim();
    if (s.length > 420) {
      const cut = s.slice(0, 420);
      const lastEnd = Math.max(cut.lastIndexOf('. '), cut.lastIndexOf('! '), cut.lastIndexOf('? '));
      s = lastEnd > 140 ? cut.slice(0, lastEnd + 1) : cut.trim() + '…';
    }
    return s;
  }

  function guessRegister(employee) {
    const name = String(employee?.display_name || employee?.name || '').trim();
    const first = name.split(/\s+/)[0]?.toLowerCase().replace(/[^a-z]/g, '') || '';
    if (FEMALE_FIRST_NAMES.has(first)) return 'female';
    if (MALE_FIRST_NAMES.has(first)) return 'male';
    const h = hashString(employee?.employee_id || employee?.id || name);
    return (h % 2 === 0) ? 'female' : 'male';
  }

  function createHqAudioEngine() {
    const state = {
      muted: readBool(STORAGE_KEYS.muted, false),
      sfxEnabled: readBool(STORAGE_KEYS.sfx, true),
      voiceEnabled: readBool(STORAGE_KEYS.voice, true),
      volume: Math.max(0, Math.min(1, readNum(STORAGE_KEYS.volume, 0.75))),
      customVoices: readJson(STORAGE_KEYS.customVoices, {}),
      unlocked: false,
      voices: [],
      englishVoices: [],
      roster: new Map(), // employee_id -> employee metadata
      castCache: new Map(), // employee_id -> { voice, voiceURI, voiceName, pitch, rate, register }
      speaking: null, // current utterance metadata
      queue: [],
      spokenTurnKeys: new Set(),
      lastSfxAt: new Map(),
      sfxLog: [],
      speechLog: [],
      listeners: new Set(),
      speakStartCallbacks: new Set(),
      speakEndCallbacks: new Set(),
      idleWaiters: [],
      watchdogTimer: null,
    };

    let audioCtx = null;
    let masterGain = null;
    let noiseBuffer = null;

    function emitState() {
      const snap = getState();
      state.listeners.forEach((fn) => {
        try { fn(snap); } catch (_) {}
      });
    }

    function ensureAudioContext() {
      if (state.muted || !state.sfxEnabled) return null;
      const Ctx = global.AudioContext || global.webkitAudioContext;
      if (!Ctx) return null;
      if (!audioCtx) {
        try {
          audioCtx = new Ctx();
          masterGain = audioCtx.createGain();
          masterGain.gain.value = state.muted ? 0 : state.volume;
          masterGain.connect(audioCtx.destination);
        } catch (_) {
          return null;
        }
      }
      if (audioCtx.state === 'suspended') {
        audioCtx.resume().then(() => {
          state.unlocked = true;
        }).catch(() => {});
      } else {
        state.unlocked = true;
      }
      if (masterGain) {
        masterGain.gain.setTargetAtTime(state.muted ? 0 : state.volume, audioCtx.currentTime, 0.015);
      }
      return audioCtx;
    }

    function getNoiseBuffer(ctx) {
      if (noiseBuffer && noiseBuffer.sampleRate === ctx.sampleRate) return noiseBuffer;
      const len = Math.floor(ctx.sampleRate * 0.25);
      const buf = ctx.createBuffer(1, len, ctx.sampleRate);
      const ch = buf.getChannelData(0);
      for (let i = 0; i < len; i++) ch[i] = (Math.random() * 2 - 1);
      noiseBuffer = buf;
      return buf;
    }

    // Unlock Web Audio silently on first user pointer/keyboard gesture
    function onFirstGesture() {
      if (!state.muted) ensureAudioContext();
      state.unlocked = true;
    }
    if (typeof window !== 'undefined') {
      window.addEventListener('pointerdown', onFirstGesture, { passive: true, once: true });
      window.addEventListener('keydown', onFirstGesture, { passive: true, once: true });
    }

    function playTone(ctx, { freq, freqEnd, type = 'sine', start = 0, duration = 0.14, gain = 0.12 }) {
      const t0 = ctx.currentTime + start;
      const osc = ctx.createOscillator();
      const env = ctx.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freq, t0);
      if (freqEnd && freqEnd !== freq) {
        osc.frequency.exponentialRampToValueAtTime(Math.max(30, freqEnd), t0 + duration);
      }
      env.gain.setValueAtTime(0.0001, t0);
      env.gain.linearRampToValueAtTime(gain, t0 + Math.min(0.014, duration * 0.22));
      env.gain.exponentialRampToValueAtTime(0.0001, t0 + duration);
      osc.connect(env);
      env.connect(masterGain);
      osc.start(t0);
      osc.stop(t0 + duration + 0.02);
    }

    function playFilteredNoise(ctx, { filterType = 'lowpass', freq = 500, q = 1.0, start = 0, duration = 0.055, gain = 0.08 }) {
      const t0 = ctx.currentTime + start;
      const src = ctx.createBufferSource();
      src.buffer = getNoiseBuffer(ctx);
      const filter = ctx.createBiquadFilter();
      filter.type = filterType;
      filter.frequency.setValueAtTime(freq, t0);
      filter.Q.setValueAtTime(q, t0);
      const env = ctx.createGain();
      env.gain.setValueAtTime(0.0001, t0);
      env.gain.linearRampToValueAtTime(gain, t0 + 0.006);
      env.gain.exponentialRampToValueAtTime(0.0001, t0 + duration);
      src.connect(filter);
      filter.connect(env);
      env.connect(masterGain);
      src.start(t0);
      src.stop(t0 + duration + 0.02);
    }

    function playEffect(kind, opts = {}) {
      if (!kind) return false;
      if (state.muted || !state.sfxEnabled) return false;
      const now = Date.now();
      const cd = opts.force ? 0 : (COOLDOWNS_MS[kind] || 220);
      const prev = state.lastSfxAt.get(kind) || 0;
      if (now - prev < cd) return false;
      state.lastSfxAt.set(kind, now);

      // Record played effect for observability & E2E verification
      state.sfxLog.push({ kind, at: now });
      if (state.sfxLog.length > 40) state.sfxLog.shift();

      const ctx = ensureAudioContext();
      if (!ctx) return true;

      switch (kind) {
        case 'footstep': {
          const jitter = 0.92 + Math.random() * 0.16;
          playFilteredNoise(ctx, { filterType: 'lowpass', freq: 340 * jitter, q: 0.9, duration: 0.048, gain: 0.085 });
          playTone(ctx, { freq: 118 * jitter, freqEnd: 74, type: 'sine', duration: 0.055, gain: 0.06 });
          break;
        }
        case 'typing': {
          const taps = 3 + Math.floor(Math.random() * 3);
          let offset = 0;
          for (let i = 0; i < taps; i++) {
            const f = 2200 + Math.random() * 1400;
            playFilteredNoise(ctx, { filterType: 'bandpass', freq: f, q: 3.2, start: offset, duration: 0.022, gain: 0.055 });
            playTone(ctx, { freq: 920 + Math.random() * 280, freqEnd: 460, type: 'triangle', start: offset, duration: 0.018, gain: 0.018 });
            offset += 0.062 + Math.random() * 0.055;
          }
          break;
        }
        case 'seat_arrive': {
          playTone(ctx, { freq: 195, freqEnd: 125, type: 'sine', duration: 0.09, gain: 0.08 });
          playFilteredNoise(ctx, { filterType: 'lowpass', freq: 420, duration: 0.06, gain: 0.05 });
          break;
        }
        case 'meeting_chime': {
          playTone(ctx, { freq: 523.25, type: 'sine', start: 0.0, duration: 0.28, gain: 0.11 });
          playTone(ctx, { freq: 659.25, type: 'triangle', start: 0.09, duration: 0.30, gain: 0.095 });
          playTone(ctx, { freq: 783.99, type: 'sine', start: 0.18, duration: 0.42, gain: 0.11 });
          break;
        }
        case 'meeting_end': {
          playTone(ctx, { freq: 659.25, type: 'sine', start: 0.0, duration: 0.22, gain: 0.09 });
          playTone(ctx, { freq: 523.25, type: 'sine', start: 0.12, duration: 0.34, gain: 0.09 });
          break;
        }
        case 'deliverable': {
          playTone(ctx, { freq: 587.33, type: 'triangle', start: 0.0, duration: 0.18, gain: 0.11 });
          playTone(ctx, { freq: 880.0, type: 'sine', start: 0.10, duration: 0.32, gain: 0.11 });
          break;
        }
        case 'qc_pass': {
          playTone(ctx, { freq: 659.25, type: 'sine', start: 0.0, duration: 0.18, gain: 0.10 });
          playTone(ctx, { freq: 830.61, type: 'sine', start: 0.08, duration: 0.20, gain: 0.095 });
          playTone(ctx, { freq: 987.77, type: 'triangle', start: 0.16, duration: 0.34, gain: 0.105 });
          break;
        }
        case 'hire_fanfare': {
          const notes = [523.25, 659.25, 783.99, 1046.5];
          notes.forEach((f, idx) => {
            playTone(ctx, { freq: f, type: idx === 3 ? 'triangle' : 'sine', start: idx * 0.085, duration: idx === 3 ? 0.42 : 0.20, gain: 0.10 });
          });
          break;
        }
        case 'chat_pop': {
          playTone(ctx, { freq: 440, freqEnd: 700, type: 'sine', duration: 0.075, gain: 0.085 });
          break;
        }
        case 'alert_warn': {
          playTone(ctx, { freq: 440, type: 'triangle', start: 0.0, duration: 0.14, gain: 0.10 });
          playTone(ctx, { freq: 369.99, type: 'triangle', start: 0.16, duration: 0.20, gain: 0.09 });
          break;
        }
        case 'ui_click': {
          playTone(ctx, { freq: 640, freqEnd: 520, type: 'sine', duration: 0.032, gain: 0.055 });
          break;
        }
        default:
          break;
      }
      return true;
    }

    function playForEvent(ev) {
      if (!ev || !ev.kind) return false;
      const k = String(ev.kind);
      if (k === 'meeting.started' || k.startsWith('cross_department.')) return playEffect('meeting_chime');
      if (k === 'meeting.ended') return playEffect('meeting_end');
      if (k === 'meeting.spoke' || k === 'employee.interaction') return playEffect('chat_pop');
      if (k === 'meeting.participants_updated') return playEffect('seat_arrive');
      if (k === 'task.queued' || k === 'task.started' || k === 'task.dispatched' || k === 'repository.draft') return playEffect('typing');
      if (k === 'task.completed' || k === 'task.accepted' || k === 'artifact.produced' || k === 'project.enrolled' || k === 'project.wizard_launched') return playEffect('deliverable');
      if (k === 'quality.inspected' || k === 'quality.passed' || k === 'repository.approved' || k === 'repository.merged') return playEffect('qc_pass');
      if (k === 'recruiting.candidate_hired' || k === 'worker.hired' || k === 'organization.appointed') return playEffect('hire_fanfare');
      if (k === 'owner.decision_requested' || k === 'decision.queued' || k === 'task.failed' || k === 'quality.rejected' || k === 'ota.failed') return playEffect('alert_warn');
      return false;
    }

    // --- System SpeechSynthesis Multi-Voice Casting ---

    function refreshSystemVoices() {
      const synth = global.speechSynthesis;
      if (!synth || typeof synth.getVoices !== 'function') {
        state.voices = [];
        state.englishVoices = [];
        return;
      }
      const all = synth.getVoices() || [];
      state.voices = all;
      const natural = all.filter((v) => !NOVELTY_VOICE_RE.test(v.name || ''));
      const english = natural.filter((v) => /^en([-_]|$)/i.test(v.lang || ''));
      // Prefer Enhanced/Premium/Natural/Google/Siri voices first, then local voices
      english.sort((a, b) => {
        const score = (v) => {
          const n = String(v.name || '');
          let sc = 0;
          if (/premium|enhanced|natural|neural|siri/i.test(n)) sc += 30;
          if (/google|microsoft|apple/i.test(n)) sc += 15;
          if (v.localService) sc += 10;
          if (/en[-_]us/i.test(v.lang || '')) sc += 5;
          return sc;
        };
        return score(b) - score(a) || String(a.name).localeCompare(String(b.name));
      });
      state.englishVoices = english.length ? english : (natural.length ? natural : all);
      rebuildVoiceCast();
    }

    if (global.speechSynthesis) {
      refreshSystemVoices();
      if (typeof global.speechSynthesis.addEventListener === 'function') {
        global.speechSynthesis.addEventListener('voiceschanged', refreshSystemVoices);
      } else {
        global.speechSynthesis.onvoiceschanged = refreshSystemVoices;
      }
    }

    function splitVoicePools() {
      const all = state.englishVoices;
      const female = [];
      const male = [];
      const neutral = [];
      all.forEach((v) => {
        const n = String(v.name || '');
        if (FEMALE_VOICE_HINTS.test(n)) female.push(v);
        else if (MALE_VOICE_HINTS.test(n)) male.push(v);
        else neutral.push(v);
      });
      return { female, male, neutral, all };
    }

    function computeAutoProfile(emp, usedVoiceURIs) {
      const empId = String(emp?.employee_id || emp?.id || emp?.name || 'employee');
      const h = hashString(empId);
      const bpVoice = (emp && emp.voice && typeof emp.voice === 'object') ? emp.voice : {};
      const bpReg = String(bpVoice.register || '').toLowerCase();
      const register = (bpReg === 'female' || bpReg === 'male' || bpReg === 'neutral') ? bpReg : guessRegister(emp);
      const pools = splitVoicePools();

      const preferred = register === 'female' ? pools.female : register === 'male' ? pools.male : pools.neutral;
      let chosen = null;
      const hint = String(bpVoice.voice_hint || '').trim().toLowerCase();
      if (hint && pools.all.length) {
        chosen = pools.all.find((v) => String(v.name || '').toLowerCase().includes(hint)) || null;
      }
      if (!chosen) {
        const unusedPreferred = preferred.filter((v) => !usedVoiceURIs.has(v.voiceURI || v.name));
        const unusedNeutral = pools.neutral.filter((v) => !usedVoiceURIs.has(v.voiceURI || v.name));
        const unusedAll = pools.all.filter((v) => !usedVoiceURIs.has(v.voiceURI || v.name));
        const pickFrom = unusedPreferred.length
          ? unusedPreferred
          : unusedNeutral.length
          ? unusedNeutral
          : preferred.length
          ? preferred
          : unusedAll.length
          ? unusedAll
          : pools.all;
        if (pickFrom.length) {
          chosen = pickFrom[h % pickFrom.length];
        }
      }
      if (chosen) usedVoiceURIs.add(chosen.voiceURI || chosen.name);

      // Subtle distinct pitch & rate per employee (or explicit blueprint voice hints when configured)
      const pitchBase = register === 'female' ? 1.06 : register === 'neutral' ? 1.0 : 0.91;
      const pitchJitter = (((h >> 4) % 9) - 4) * 0.028; // -0.112 .. +0.112
      const rawPitch = Number.isFinite(Number(bpVoice.pitch)) ? Number(bpVoice.pitch) : (pitchBase + pitchJitter);
      const pitch = Math.round(Math.max(0.80, Math.min(1.24, rawPitch)) * 100) / 100;
      const rawRate = Number.isFinite(Number(bpVoice.rate)) ? Number(bpVoice.rate) : (0.97 + (((h >> 10) % 7) * 0.022));
      const rate = Math.round(Math.max(0.85, Math.min(1.25, rawRate)) * 100) / 100;

      return {
        employeeId: empId,
        displayName: String(emp?.display_name || emp?.name || empId),
        departmentId: String(emp?.department_id || ''),
        voice: chosen,
        voiceURI: chosen ? (chosen.voiceURI || chosen.name) : `synth-${register}-${(h % 8) + 1}`,
        voiceName: chosen ? chosen.name : `${register === 'female' ? 'Alto' : register === 'neutral' ? 'Studio' : 'Baritone'} Voice #${(h % 8) + 1}`,
        pitch,
        rate,
        register,
        customized: Boolean(bpVoice.register || bpVoice.pitch || bpVoice.rate || bpVoice.voice_hint),
      };
    }

    function rebuildVoiceCast() {
      state.castCache.clear();
      const used = new Set();
      const sorted = Array.from(state.roster.values()).sort((a, b) =>
        String(a.employee_id || a.id || '').localeCompare(String(b.employee_id || b.id || ''))
      );
      sorted.forEach((emp) => {
        const id = String(emp.employee_id || emp.id || '');
        if (!id) return;
        const prof = computeAutoProfile(emp, used);
        const custom = state.customVoices[id];
        if (custom && typeof custom === 'object') {
          if (custom.voiceURI) {
            const match = state.voices.find((v) => (v.voiceURI || v.name) === custom.voiceURI);
            if (match) {
              prof.voice = match;
              prof.voiceURI = match.voiceURI || match.name;
              prof.voiceName = match.name;
              prof.customized = true;
            }
          }
          if (typeof custom.pitch === 'number') prof.pitch = Math.max(0.7, Math.min(1.4, custom.pitch));
          if (typeof custom.rate === 'number') prof.rate = Math.max(0.8, Math.min(1.3, custom.rate));
        }
        state.castCache.set(id, prof);
      });
      emitState();
    }

    function registerEmployees(employees) {
      if (!Array.isArray(employees)) return;
      let changed = false;
      employees.forEach((emp) => {
        const id = String(emp?.employee_id || emp?.id || '').trim();
        if (!id) return;
        const prev = state.roster.get(id);
        const next = {
          employee_id: id,
          display_name: String(emp.display_name || emp.name || prev?.display_name || id),
          department_id: String(emp.department_id || prev?.department_id || ''),
          position_id: String(emp.position_id || prev?.position_id || ''),
        };
        if (!prev || prev.display_name !== next.display_name || prev.department_id !== next.department_id) {
          state.roster.set(id, next);
          changed = true;
        }
      });
      if (changed || state.castCache.size !== state.roster.size) {
        rebuildVoiceCast();
      }
    }

    function getVoiceProfile(employeeOrId, fallbackName) {
      const isObj = employeeOrId && typeof employeeOrId === 'object';
      const id = String(isObj ? (employeeOrId.employee_id || employeeOrId.id || '') : (employeeOrId || '')).trim();
      if (!id) {
        return computeAutoProfile({ id: 'staff', display_name: fallbackName || 'Staff' }, new Set());
      }
      if (!state.castCache.has(id)) {
        const meta = isObj
          ? employeeOrId
          : { employee_id: id, display_name: fallbackName || id };
        state.roster.set(id, {
          employee_id: id,
          display_name: String(meta.display_name || meta.name || fallbackName || id),
          department_id: String(meta.department_id || ''),
          position_id: String(meta.position_id || ''),
        });
        rebuildVoiceCast();
      }
      return state.castCache.get(id);
    }

    function setCustomVoice(employeeId, voiceURI, opts = {}) {
      const id = String(employeeId || '').trim();
      if (!id) return;
      if (!voiceURI) {
        delete state.customVoices[id];
      } else {
        state.customVoices[id] = {
          voiceURI: String(voiceURI),
          pitch: typeof opts.pitch === 'number' ? opts.pitch : undefined,
          rate: typeof opts.rate === 'number' ? opts.rate : undefined,
        };
      }
      saveStorage(STORAGE_KEYS.customVoices, JSON.stringify(state.customVoices));
      rebuildVoiceCast();
    }

    // --- Real-Time Speech Playback Queue ---

    function clearWatchdog() {
      if (state.watchdogTimer) {
        clearTimeout(state.watchdogTimer);
        state.watchdogTimer = null;
      }
    }

    function resolveIdleWaiters() {
      if (state.speaking || state.queue.length) return;
      const waiters = state.idleWaiters.splice(0, state.idleWaiters.length);
      waiters.forEach((fn) => {
        try { fn(); } catch (_) {}
      });
    }

    function finishCurrent(entry) {
      clearWatchdog();
      if (state.speaking !== entry) return;
      state.speaking = null;
      state.speakEndCallbacks.forEach((fn) => {
        try { fn(entry); } catch (_) {}
      });
      emitState();
      if (state.queue.length && !state.muted && state.voiceEnabled) {
        setTimeout(pumpQueue, 180);
      } else {
        resolveIdleWaiters();
      }
    }

    function pumpQueue() {
      if (state.speaking) return;
      if (state.muted || !state.voiceEnabled) {
        state.queue.length = 0;
        resolveIdleWaiters();
        return;
      }
      const next = state.queue.shift();
      if (!next) {
        resolveIdleWaiters();
        return;
      }
      state.speaking = next;
      state.speechLog.push({
        employeeId: next.employeeId,
        name: next.name,
        voiceName: next.profile.voiceName,
        voiceURI: next.profile.voiceURI,
        pitch: next.profile.pitch,
        rate: next.profile.rate,
        text: next.spokenText,
        at: Date.now(),
      });
      if (state.speechLog.length > 30) state.speechLog.shift();

      state.speakStartCallbacks.forEach((fn) => {
        try { fn(next); } catch (_) {}
      });
      emitState();

      const synth = global.speechSynthesis;
      const UtteranceCtor = global.SpeechSynthesisUtterance;
      const estMs = Math.max(1400, Math.min(18000, Math.round(next.spokenText.length * 68)));

      if (!synth || !UtteranceCtor) {
        // Graceful fallback if speechSynthesis API is unavailable in the environment
        state.watchdogTimer = setTimeout(() => finishCurrent(next), Math.min(2400, estMs));
        return;
      }

      try {
        const utt = new UtteranceCtor(next.spokenText);
        if (next.profile.voice) utt.voice = next.profile.voice;
        utt.lang = (next.profile.voice && next.profile.voice.lang) || 'en-US';
        utt.pitch = next.profile.pitch;
        utt.rate = next.profile.rate;
        utt.volume = Math.max(0.05, Math.min(1, state.volume));

        let settled = false;
        const done = () => {
          if (settled) return;
          settled = true;
          finishCurrent(next);
        };
        utt.onend = done;
        utt.onerror = done;

        // Watchdog protects against browsers where SpeechSynthesisUtterance never fires onend
        state.watchdogTimer = setTimeout(done, estMs + 4500);
        synth.speak(utt);
      } catch (_) {
        state.watchdogTimer = setTimeout(() => finishCurrent(next), 1200);
      }
    }

    function speakEmployee(opts) {
      if (!opts) return null;
      const employeeId = String(opts.employeeId || opts.employee_id || '').trim();
      const name = String(opts.name || opts.display_name || employeeId || 'Employee').trim();
      const rawText = String(opts.text || '').trim();
      const turnKey = opts.turnKey ? String(opts.turnKey) : '';
      const force = Boolean(opts.force);

      if (!rawText) return null;
      if (turnKey && !force) {
        if (state.spokenTurnKeys.has(turnKey)) return null;
        state.spokenTurnKeys.add(turnKey);
        if (state.spokenTurnKeys.size > 200) {
          const first = state.spokenTurnKeys.values().next().value;
          state.spokenTurnKeys.delete(first);
        }
      }

      const profile = getVoiceProfile(
        { employee_id: employeeId, display_name: name, department_id: opts.departmentId || opts.department_id || '' },
        name
      );

      if (state.muted || !state.voiceEnabled) {
        return { queued: false, muted: true, profile };
      }

      const spokenText = cleanTextForSpeech(rawText);
      if (!spokenText) return null;

      // Subtle speech pop before speaking
      if (!opts.silentPop) playEffect('chat_pop');

      const entry = {
        employeeId,
        name: profile.displayName || name,
        text: rawText,
        spokenText,
        turnKey,
        meeting: Boolean(opts.meeting),
        profile,
      };

      if (opts.interrupt) {
        stopSpeech(false);
      }
      state.queue.push(entry);
      pumpQueue();
      return { queued: true, muted: false, profile, entry };
    }

    function stopSpeech(clearAll = true) {
      clearWatchdog();
      if (clearAll) state.queue.length = 0;
      const prev = state.speaking;
      state.speaking = null;
      try {
        if (global.speechSynthesis) global.speechSynthesis.cancel();
      } catch (_) {}
      if (prev) {
        state.speakEndCallbacks.forEach((fn) => {
          try { fn(prev); } catch (_) {}
        });
      }
      emitState();
      resolveIdleWaiters();
    }

    function skipCurrent() {
      clearWatchdog();
      const prev = state.speaking;
      state.speaking = null;
      try {
        if (global.speechSynthesis) global.speechSynthesis.cancel();
      } catch (_) {}
      if (prev) {
        state.speakEndCallbacks.forEach((fn) => {
          try { fn(prev); } catch (_) {}
        });
      }
      emitState();
      if (state.queue.length && !state.muted && state.voiceEnabled) {
        setTimeout(pumpQueue, 120);
      } else {
        resolveIdleWaiters();
      }
    }

    function waitUntilIdle(maxWaitMs = 11000) {
      if (state.muted || !state.voiceEnabled) return Promise.resolve();
      if (!state.speaking && !state.queue.length) return Promise.resolve();
      return new Promise((resolve) => {
        let done = false;
        const finish = () => {
          if (done) return;
          done = true;
          clearTimeout(timer);
          resolve();
        };
        const timer = setTimeout(finish, maxWaitMs);
        state.idleWaiters.push(finish);
      });
    }

    function setMuted(flag) {
      state.muted = Boolean(flag);
      saveStorage(STORAGE_KEYS.muted, state.muted ? '1' : '0');
      if (state.muted) {
        stopSpeech(true);
        if (masterGain && audioCtx) {
          masterGain.gain.setTargetAtTime(0, audioCtx.currentTime, 0.015);
        }
      } else {
        ensureAudioContext();
        playEffect('ui_click', { force: true });
      }
      emitState();
      return state.muted;
    }

    function toggleMuted() {
      return setMuted(!state.muted);
    }

    function setSfxEnabled(flag) {
      state.sfxEnabled = Boolean(flag);
      saveStorage(STORAGE_KEYS.sfx, state.sfxEnabled ? '1' : '0');
      emitState();
    }

    function setVoiceEnabled(flag) {
      state.voiceEnabled = Boolean(flag);
      saveStorage(STORAGE_KEYS.voice, state.voiceEnabled ? '1' : '0');
      if (!state.voiceEnabled) stopSpeech(true);
      emitState();
    }

    function setVolume(val) {
      const v = Math.max(0, Math.min(1, Number(val)));
      if (Number.isNaN(v)) return;
      state.volume = Math.round(v * 100) / 100;
      saveStorage(STORAGE_KEYS.volume, state.volume);
      if (masterGain && audioCtx && !state.muted) {
        masterGain.gain.setTargetAtTime(state.volume, audioCtx.currentTime, 0.015);
      }
      emitState();
    }

    function getState() {
      return {
        muted: state.muted,
        sfxEnabled: state.sfxEnabled,
        voiceEnabled: state.voiceEnabled,
        volume: state.volume,
        speaking: state.speaking
          ? {
              employeeId: state.speaking.employeeId,
              name: state.speaking.name,
              voiceName: state.speaking.profile.voiceName,
              text: state.speaking.spokenText,
            }
          : null,
        queueLength: state.queue.length,
        availableVoicesCount: state.englishVoices.length,
        cast: Array.from(state.castCache.values()).map((p) => ({
          employeeId: p.employeeId,
          displayName: p.displayName,
          departmentId: p.departmentId,
          voiceURI: p.voiceURI,
          voiceName: p.voiceName,
          pitch: p.pitch,
          rate: p.rate,
          register: p.register,
          customized: p.customized,
        })),
        sfxLog: state.sfxLog.slice(-15),
        speechLog: state.speechLog.slice(-15),
      };
    }

    function getAvailableVoices() {
      return state.englishVoices.map((v) => ({
        voiceURI: v.voiceURI || v.name,
        name: v.name,
        lang: v.lang,
        localService: Boolean(v.localService),
      }));
    }

    function subscribe(fn) {
      state.listeners.add(fn);
      return () => state.listeners.delete(fn);
    }

    function onSpeakStart(fn) {
      state.speakStartCallbacks.add(fn);
      return () => state.speakStartCallbacks.delete(fn);
    }

    function onSpeakEnd(fn) {
      state.speakEndCallbacks.add(fn);
      return () => state.speakEndCallbacks.delete(fn);
    }

    return {
      playEffect,
      playForEvent,
      registerEmployees,
      getVoiceProfile,
      setCustomVoice,
      getAvailableVoices,
      speakEmployee,
      stopSpeech,
      skipCurrent,
      waitUntilIdle,
      setMuted,
      toggleMuted,
      setSfxEnabled,
      setVoiceEnabled,
      setVolume,
      getState,
      subscribe,
      onSpeakStart,
      onSpeakEnd,
      cleanTextForSpeech,
    };
  }

  global.FSHqAudio = createHqAudioEngine();
})(window);
