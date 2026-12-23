/* Bease · FX: sonidos sintetizados (Web Audio), partículas, confeti y microinteracciones */
(() => {
  'use strict';

  // ============================================================ SONIDO
  const Sound = (() => {
    let ctx = null, master = null, wet = null;
    let enabled = true, volume = 0.7, lastHover = 0;
    const canUse = !!(window.AudioContext || window.webkitAudioContext);
    // Cada paquete es un instrumento distinto: cambia el timbre, el ataque, la cola y el ruido.
    const PACKS = {
      // noise: volumen y filtro del ruido; wet: cuanta reverberacion
      snow: { noise: 0.8, lowpass: 900, wet: 0.9 },
      crystal: { noise: 0.25, wet: 2.2 },
      wood: { noise: 0.35, lowpass: 2600, wet: 0.35 },
      scifi: { noise: 0.9, wet: 1.1 },
      bubble: { noise: 0.15, lowpass: 1800, wet: 0.5 },
      retro: { noise: 0.25, wet: 0.04 },
    };
    let pack = 'snow';
    function mix() { return PACKS[pack] || PACKS.snow; }

    function applyGain() {
      if (!ctx || !master) return;
      const target = enabled ? Math.max(0, Math.min(1, volume)) * 0.92 : 0;
      try { master.gain.setTargetAtTime(target, ctx.currentTime, 0.03); } catch (_) { master.gain.value = target; }
    }

    // mezcla comun del sonido en vivo y del generado; level null = volumen actual
    function graph(level) {
      master = ctx.createGain();
      master.gain.value = 0;
      const comp = ctx.createDynamicsCompressor();
      comp.threshold.value = -16; comp.knee.value = 20; comp.ratio.value = 5; comp.attack.value = 0.004; comp.release.value = 0.18;
      master.connect(comp); comp.connect(ctx.destination);
      // reverberación corta: ruido con caída exponencial
      const len = Math.max(1, Math.floor(ctx.sampleRate * 1.35));
      const buf = ctx.createBuffer(2, len, ctx.sampleRate);
      for (let ch = 0; ch < 2; ch++) {
        const d = buf.getChannelData(ch);
        for (let i = 0; i < len; i++) {
          const t = i / len;
          d[i] = (Math.random() * 2 - 1) * Math.pow(1 - t, 2.6) * (ch ? 0.9 : 1);
        }
      }
      const conv = ctx.createConvolver(); conv.buffer = buf;
      wet = ctx.createGain(); wet.gain.value = 0.24;
      wet.connect(conv); conv.connect(master);
      if (level !== null) master.gain.value = level * 0.92;
    }

    function build() {
      if (ctx || !canUse) return ctx;
      try {
        const AC = window.AudioContext || window.webkitAudioContext;
        ctx = new AC();
        graph(null);
        applyGain();
      } catch (_) { ctx = null; }
      return ctx;
    }

    // Genera un sonido con el paquete actual fuera de linea, para el menu del juego.
    function renderCue(kind, seconds) {
      const OAC = window.OfflineAudioContext || window.webkitOfflineAudioContext;
      const c = new OAC(1, Math.ceil(44100 * seconds), 44100);
      const live = { ctx, master, wet };
      try {
        ctx = c; master = null; wet = null;
        graph(1);
        P[kind]();
      } finally {
        ({ ctx, master, wet } = live);
      }
      return c.startRendering();
    }

    function env(gain, t0, attack, dur, peak) {
      gain.gain.setValueAtTime(0.0001, t0);
      gain.gain.linearRampToValueAtTime(Math.max(0.0002, peak), t0 + attack);
      gain.gain.exponentialRampToValueAtTime(0.0001, t0 + attack + dur);
    }

    // un oscilador con su envolvente; path = [[frecuencia, segundo], ...]
    function osc(type, path, t0, attack, dur, gain, ws, opt = {}) {
      const o = ctx.createOscillator();
      o.type = type;
      o.detune.setValueAtTime(opt.detune || 0, t0);
      o.frequency.setValueAtTime(Math.max(20, path[0][0]), t0);
      for (let i = 1; i < path.length; i++) {
        const [f, at] = path[i];
        if (opt.steps) o.frequency.setValueAtTime(Math.max(20, f), t0 + at);
        else o.frequency.exponentialRampToValueAtTime(Math.max(20, f), t0 + at);
      }
      const g = ctx.createGain(); env(g, t0, attack, dur, gain);
      let head = o;
      if (opt.filter) {
        const flt = ctx.createBiquadFilter(); flt.type = 'lowpass'; flt.Q.value = opt.filter[2] || 1;
        flt.frequency.setValueAtTime(opt.filter[0], t0);
        flt.frequency.exponentialRampToValueAtTime(opt.filter[1], t0 + attack + dur);
        o.connect(flt); head = flt;
      }
      head.connect(g); g.connect(master);
      if (wet && ws) { const w = ctx.createGain(); w.gain.value = Math.min(1, ws); g.connect(w); w.connect(wet); }
      o.start(t0); o.stop(t0 + attack + dur + 0.1);
    }

    const VOICES = {
      // nieve: grave, redondo y apagado, como pisar nieve
      snow(f, f2, t0, d, g, ws) {
        const low = f * 0.5;
        osc('sine', [[low, 0], [(f2 || f * 0.8) * 0.5, d]], t0, 0.018, d * 1.1, g * 1.5, ws, { filter: [1100, 260] });
        osc('triangle', [[low * 0.5, 0]], t0, 0.01, d * 0.5, g * 0.7, ws * 0.5, { filter: [600, 200] });
      },
      // cristal: agudo, parciales que no cuadran (vidrio) y cola muy larga
      crystal(f, f2, t0, d, g, ws) {
        const hi = f * 2;
        const long = Math.min(1.8, d * 3.2);
        osc('sine', [[hi, 0]], t0, 0.001, long, g * 0.75, ws);
        osc('sine', [[hi * 2.76, 0]], t0, 0.001, long * 0.45, g * 0.32, ws);
        osc('sine', [[hi * 5.4, 0]], t0, 0.001, long * 0.2, g * 0.16, ws);
      },
      // marimba: ataque de maza y apagado rapido
      wood(f, f2, t0, d, g, ws) {
        const short = Math.max(0.09, Math.min(0.32, d * 0.8));
        osc('sine', [[f * 0.75, 0]], t0, 0.002, short, g * 1.5, ws);
        osc('sine', [[f * 3, 0]], t0, 0.001, short * 0.22, g * 0.55, ws * 0.3);
      },
      // nave: dos sierras desafinadas que barren de abajo arriba
      scifi(f, f2, t0, d, g, ws) {
        const len = Math.max(0.08, d * 1.4);
        const up = !f2 || f2 >= f;
        const path = [[f * (up ? 0.35 : 1.8), 0], [f * (up ? 1.6 : 0.3), len]];
        osc('sawtooth', path, t0, 0.008, len, g * 0.55, ws, { filter: [500, 6000, 9], detune: -18 });
        osc('sawtooth', path, t0, 0.008, len, g * 0.55, ws, { filter: [500, 6000, 9], detune: 18 });
      },
      // burbujas: el tono sube de golpe
      bubble(f, f2, t0, d, g, ws) {
        const len = Math.max(0.06, Math.min(0.2, d * 0.7));
        osc('sine', [[f * 0.45, 0], [f * 1.9, len]], t0, 0.006, len, g * 1.5, ws);
      },
      // retro: onda cuadrada saltando entre notas
      retro(f, f2, t0, d, g, ws) {
        const len = Math.max(0.06, d * 0.8);
        const a = f * 0.5;
        const path = [[a, 0], [a * 1.26, len / 3], [(f2 ? f2 * 0.5 : a * 1.5), (len * 2) / 3]];
        osc('square', path, t0, 0.001, len, g * 0.85, ws, { steps: true });
      },
    };

    function tone(opt) {
      if (!ctx) return;
      const { f = 440, f2 = null, t = 0, dur = 0.2, gain = 0.15, wetSend = 0.35 } = opt;
      const voice = VOICES[pack] || VOICES.snow;
      voice(f, f2, ctx.currentTime + t, dur, gain, wetSend * mix().wet);
    }

    function noise(opt) {
      if (!ctx) return;
      const { t = 0, dur = 0.2, gain = 0.12, type = 'bandpass', f = 1200, f2 = null, q = 1.2, attack = 0.01, wetSend = 0.25 } = opt;
      const m = mix();
      const du = dur, ga = gain * m.noise, ws = wetSend * m.wet;
      const t0 = ctx.currentTime + t;
      const n = Math.max(1, Math.floor(ctx.sampleRate * (attack + du + 0.06)));
      const buf = ctx.createBuffer(1, n, ctx.sampleRate);
      const d = buf.getChannelData(0);
      for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
      const src = ctx.createBufferSource(); src.buffer = buf;
      const flt = ctx.createBiquadFilter(); flt.type = type; flt.Q.value = q;
      const top = (m.lowpass || 20000);
      flt.frequency.setValueAtTime(Math.max(30, Math.min(top, f)), t0);
      if (f2) flt.frequency.exponentialRampToValueAtTime(Math.max(30, Math.min(top, f2)), t0 + attack + du);
      const g = ctx.createGain(); env(g, t0, attack, du, ga);
      src.connect(flt); flt.connect(g); g.connect(master);
      if (wet && ws) { const w = ctx.createGain(); w.gain.value = Math.min(1, ws); g.connect(w); w.connect(wet); }
      src.start(t0);
    }

    function bell(f, t = 0, gain = 0.16, dur = 0.55, wetSend = 0.55) {
      tone({ f, t, dur, gain, wetSend });
    }

    const P = {
      hover() { tone({ f: 1500, f2: 1900, type: 'sine', dur: 0.045, gain: 0.032, attack: 0.004, wetSend: 0.15 }); },
      click() {
        tone({ f: 620, f2: 230, type: 'triangle', dur: 0.09, gain: 0.14, attack: 0.003, wetSend: 0.18 });
        noise({ dur: 0.035, gain: 0.05, type: 'highpass', f: 2400, q: 0.7, wetSend: 0 });
      },
      winclick() { tone({ f: 480, f2: 300, type: 'sine', dur: 0.07, gain: 0.085, attack: 0.003, wetSend: 0.12 }); },
      tab() {
        bell(784, 0, 0.09, 0.22, 0.35); bell(1175, 0.055, 0.075, 0.26, 0.4);
        noise({ dur: 0.16, gain: 0.025, type: 'bandpass', f: 600, f2: 2600, q: 0.8, attack: 0.02, wetSend: 0.2 });
      },
      select() { tone({ f: 700, f2: 860, type: 'triangle', dur: 0.06, gain: 0.085, attack: 0.003, wetSend: 0.25 }); },
      open() { tone({ f: 360, f2: 600, type: 'sine', dur: 0.13, gain: 0.1, attack: 0.006, wetSend: 0.3 }); },
      close() { tone({ f: 560, f2: 320, type: 'sine', dur: 0.12, gain: 0.09, attack: 0.004, wetSend: 0.25 }); },
      toggleOn() { tone({ f: 520, f2: 820, type: 'triangle', dur: 0.11, gain: 0.11, attack: 0.006, wetSend: 0.3 }); bell(1040, 0.07, 0.055, 0.25, 0.4); },
      toggleOff() { tone({ f: 640, f2: 360, type: 'triangle', dur: 0.11, gain: 0.1, attack: 0.005, wetSend: 0.25 }); },
      save() {
        [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => bell(f, i * 0.075, 0.115, 0.6, 0.6));
        noise({ t: 0.05, dur: 0.5, gain: 0.025, type: 'highpass', f: 5200, q: 0.6, wetSend: 0.5 });
      },
      error() {
        tone({ f: 190, f2: 150, type: 'sawtooth', dur: 0.16, gain: 0.085, attack: 0.005, wetSend: 0.15 });
        tone({ f: 150, f2: 118, type: 'sawtooth', t: 0.17, dur: 0.2, gain: 0.08, attack: 0.005, wetSend: 0.15 });
      },
      launch() {
        noise({ dur: 1.15, gain: 0.11, type: 'bandpass', f: 220, f2: 3800, q: 0.9, attack: 0.25, wetSend: 0.35 });
        [392, 523.25, 659.25, 783.99, 1046.5, 1318.5].forEach((f, i) => bell(f, 0.25 + i * 0.085, 0.12, 0.7, 0.65));
        noise({ t: 0.95, dur: 0.5, gain: 0.045, type: 'highpass', f: 6000, q: 0.7, attack: 0.05, wetSend: 0.5 });
      },
      launchDone() {
        [1046.5, 1318.5, 1568].forEach((f, i) => bell(f, i * 0.06, 0.11, 0.55, 0.6));
        noise({ dur: 0.45, gain: 0.035, type: 'highpass', f: 6800, q: 0.6, wetSend: 0.5 });
      },
      stop() {
        tone({ f: 620, f2: 260, type: 'sine', dur: 0.42, gain: 0.12, attack: 0.01, wetSend: 0.35 });
        tone({ f: 310, f2: 130, type: 'triangle', t: 0.04, dur: 0.45, gain: 0.07, attack: 0.01, wetSend: 0.3 });
      },
      xmasOn() {
        for (let i = 0; i < 7; i++) noise({ t: i * 0.055, dur: 0.05, gain: 0.055 + (i % 2) * 0.02, type: 'bandpass', f: 3800 + (i % 3) * 500, q: 6, attack: 0.004, wetSend: 0.45 });
        [659.25, 830.6, 987.8, 1318.5].forEach((f, i) => bell(f, 0.08 + i * 0.075, 0.085, 0.5, 0.6));
      },
      xmasOff() {
        noise({ dur: 0.45, gain: 0.06, type: 'bandpass', f: 2600, f2: 500, q: 0.9, attack: 0.04, wetSend: 0.3 });
        tone({ f: 700, f2: 300, type: 'sine', dur: 0.35, gain: 0.07, attack: 0.02, wetSend: 0.3 });
      },
      intro() {
        [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => bell(f, i * 0.13, 0.075, 1.0, 0.7));
        noise({ t: 0.1, dur: 1.1, gain: 0.022, type: 'highpass', f: 5600, q: 0.6, attack: 0.4, wetSend: 0.5 });
      },
      sparkle() { [1568, 1975.5, 2349.3, 2637].forEach((f, i) => bell(f, i * 0.05, 0.07, 0.45, 0.65)); },
      tick() { tone({ f: 1100, type: 'sine', dur: 0.025, gain: 0.03, attack: 0.003, wetSend: 0.1 }); },
    };

    function play(kind) {
      if (!enabled || !ctx) return;
      if (ctx.state === 'suspended') { try { ctx.resume(); } catch (_) { /* noop */ } }
      if (kind === 'hover') {
        const n = performance.now();
        if (n - lastHover < 70) return;
        lastHover = n;
      }
      const fn = P[kind];
      if (!fn) return;
      try { fn(); } catch (_) { /* noop */ }
    }

    return {
      unlock() {
        build();
        if (ctx && ctx.state === 'suspended') { try { ctx.resume(); } catch (_) { /* noop */ } }
      },
      play,
      renderCue,
      setEnabled(v) { enabled = !!v; applyGain(); },
      setVolume(v) { volume = Math.max(0, Math.min(1, Number(v) || 0)); applyGain(); },
      setPack(name) { pack = PACKS[name] ? name : 'snow'; },
      get pack() { return pack; },
      get enabled() { return enabled; },
      get ready() { return !!ctx; },
    };
  })();

  // ============================================================ CANVAS FX (confeti + polvo dorado)
  const FX = (() => {
    const canvas = document.getElementById('fx');
    const ctx = canvas ? canvas.getContext('2d') : null;
    const root = document.documentElement;
    const FRAME_MS = 1000 / 60;
    const MAX_DT = 0.05;
    const DUST_COUNT = 14;
    let W = 0, H = 0, DPR = 1, parts = [], dust = [], raf = 0, last = 0, acc = 0, dustOn = false;
    let blurred = false;
    let sprites = null;
    const COLORS = ['#ffd45c', '#ffe89a', '#6ab0ff', '#ffffff', '#ff8a8a', '#5be0a8', '#f3c64f', '#9cc8ff'];

    function buildSprites() {
      if (sprites) return;
      const make = (golden, spark) => {
        const c = document.createElement('canvas');
        c.width = c.height = 64;
        const g = c.getContext('2d');
        if (!g) return c;
        const cx = 32;
        const grad = g.createRadialGradient(cx, cx, 0, cx, cx, 22);
        if (golden) {
          grad.addColorStop(0, 'rgba(255, 244, 200, .95)');
          grad.addColorStop(0.4, 'rgba(255, 212, 92, .55)');
          grad.addColorStop(1, 'rgba(255, 200, 70, 0)');
        } else {
          grad.addColorStop(0, 'rgba(255, 255, 255, .95)');
          grad.addColorStop(0.4, 'rgba(180, 215, 255, .5)');
          grad.addColorStop(1, 'rgba(180, 215, 255, 0)');
        }
        g.fillStyle = grad;
        g.beginPath(); g.arc(cx, cx, 22, 0, Math.PI * 2); g.fill();
        g.save();
        g.shadowColor = golden ? 'rgba(255, 200, 70, .95)' : 'rgba(180, 215, 255, .95)';
        g.shadowBlur = 8;
        g.fillStyle = golden ? '#ffe28a' : '#ffffff';
        g.beginPath(); g.arc(cx, cx, 5, 0, Math.PI * 2); g.fill();
        g.restore();
        if (spark) {
          g.strokeStyle = '#fff3bd';
          g.lineWidth = 2;
          g.beginPath();
          g.moveTo(cx - 18, cx); g.lineTo(cx + 18, cx);
          g.moveTo(cx, cx - 18); g.lineTo(cx, cx + 18);
          g.stroke();
        }
        return c;
      };
      sprites = { gold: make(true, false), goldSpark: make(true, true), white: make(false, false) };
    }

    function canRun() {
      return !document.hidden && !blurred && !root.classList.contains('fx-paused') && !root.classList.contains('anim-off');
    }

    function resize() {
      if (!canvas) return;
      DPR = Math.min(window.devicePixelRatio || 1, 1.25);
      W = window.innerWidth; H = window.innerHeight;
      canvas.width = Math.max(1, Math.floor(W * DPR));
      canvas.height = Math.max(1, Math.floor(H * DPR));
      canvas.style.width = W + 'px'; canvas.style.height = H + 'px';
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    }

    function makeDust(initial = true) {
      return {
        x: Math.random() * W,
        y: initial ? Math.random() * H : H + 10 + Math.random() * 40,
        r: 1 + Math.random() * 2.2,
        vy: 6 + Math.random() * 16,
        vx: (Math.random() - 0.5) * 10,
        phase: Math.random() * Math.PI * 2,
        speed: 0.6 + Math.random() * 1.4,
        gold: Math.random() < 0.6,
        alpha: 0.25 + Math.random() * 0.55,
      };
    }

    function setDust(on) {
      dustOn = !!on;
      if (dustOn && dust.length === 0 && W > 0) {
        for (let i = 0; i < DUST_COUNT; i++) dust.push(makeDust(true));
      }
      if (!dustOn) dust = [];
      syncLoop();
    }

    function stopLoop() {
      if (raf) { cancelAnimationFrame(raf); raf = 0; }
    }

    function ensureLoop() {
      if (!ctx || raf || !canRun() || !(dustOn || parts.length)) return;
      last = 0;
      acc = 0;
      raf = requestAnimationFrame(step);
    }

    function syncLoop() {
      if (root.classList.contains('anim-off')) {  // sin animaciones no quedan chispas congeladas
        parts.length = 0;
        if (ctx) ctx.clearRect(0, 0, W, H);
      }
      if (dustOn || parts.length) {
        if (canRun()) ensureLoop();
        else stopLoop();
      } else {
        stopLoop();
      }
    }

    function syncPauseClass() {
      if (document.hidden || blurred) root.classList.add('fx-paused');
      else root.classList.remove('fx-paused');
      syncLoop();
    }

    function step(now) {
      raf = 0;
      if (!ctx || !canRun()) return;
      if (!last) { last = now; acc = FRAME_MS; }
      // Acumulador con timestamps de rAF: un dibujo por fotograma, sin déficit.
      acc += Math.min(MAX_DT * 1000, Math.max(0, now - last));
      last = now;
      if (acc < FRAME_MS - 0.5) {
        raf = requestAnimationFrame(step);
        return;
      }
      const dt = Math.min(MAX_DT, acc / 1000);
      acc = 0;
      ctx.clearRect(0, 0, W, H);

      // polvo dorado ascendente (sprites pre-renderizados, sin shadowBlur por partícula)
      if (dustOn) {
        for (const d of dust) {
          d.y -= d.vy * dt;
          d.x += Math.sin(now / 1000 * d.speed + d.phase) * 6 * dt + d.vx * dt;
          if (d.y < -12) { Object.assign(d, makeDust(false)); }
          const a = d.alpha * (0.55 + 0.45 * Math.sin(now / 1000 * 2.2 * d.speed + d.phase));
          const spr = d.gold ? (d.r > 2.2 ? sprites.goldSpark : sprites.gold) : sprites.white;
          const s = 26 + d.r * 4;
          ctx.globalAlpha = Math.max(0, Math.min(1, a));
          ctx.drawImage(spr, d.x - s / 2, d.y - s / 2, s, s);
        }
        ctx.globalAlpha = 1;
      }

      // confeti / chispas (sin shadowBlur; transform por partícula sin save/restore)
      if (parts.length) {
        ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
        for (let i = parts.length - 1; i >= 0; i--) {
          const p = parts[i];
          p.life -= dt;
          if (p.life <= 0) { parts.splice(i, 1); continue; }
          p.vy += p.g * dt;
          p.vx *= (1 - p.drag * dt);
          p.x += p.vx * dt; p.y += p.vy * dt;
          p.rot += p.vr * dt;
          const t = p.life / p.maxLife;
          const a = Math.min(1, t * 2.2) * p.alpha;
          ctx.setTransform(DPR, 0, 0, DPR, DPR * p.x, DPR * p.y);
          ctx.globalAlpha = Math.max(0, Math.min(1, a));
          ctx.rotate(p.rot);
          ctx.fillStyle = p.color;
          if (p.shape === 'circle') {
            ctx.beginPath(); ctx.arc(0, 0, p.size * 0.5, 0, Math.PI * 2); ctx.fill();
          } else if (p.shape === 'star') {
            const s = p.size;
            ctx.beginPath();
            ctx.moveTo(0, -s); ctx.lineTo(s * 0.26, -s * 0.26); ctx.lineTo(s, 0); ctx.lineTo(s * 0.26, s * 0.26);
            ctx.lineTo(0, s); ctx.lineTo(-s * 0.26, s * 0.26); ctx.lineTo(-s, 0); ctx.lineTo(-s * 0.26, -s * 0.26);
            ctx.closePath(); ctx.fill();
          } else {
            ctx.fillRect(-p.size * 0.5, -p.size * 0.28, p.size, p.size * 0.56);
          }
        }
        ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
        ctx.globalAlpha = 1;
      }

      if ((dustOn || parts.length) && canRun()) raf = requestAnimationFrame(step);
    }

    function burst(x, y, opts = {}) {
      if (!ctx || root.classList.contains('anim-off')) return;
      if (W === 0) resize();
      const count = opts.count || 46;
      const spread = opts.spread || 360;
      const power = opts.power || 520;
      const baseAngle = opts.angle != null ? opts.angle : -Math.PI / 2;
      const gravity = opts.gravity != null ? opts.gravity : 980;
      for (let i = 0; i < count; i++) {
        const ang = baseAngle + (Math.random() - 0.5) * (spread * Math.PI / 180);
        const sp = power * (0.35 + Math.random() * 0.85);
        const life = 0.9 + Math.random() * (opts.life || 0.9);
        const shapeRoll = Math.random();
        parts.push({
          x: x + (Math.random() - 0.5) * 8, y: y + (Math.random() - 0.5) * 8,
          vx: Math.cos(ang) * sp, vy: Math.sin(ang) * sp,
          g: gravity * (0.8 + Math.random() * 0.5), drag: 1.2 + Math.random() * 1.6,
          life, maxLife: life, alpha: 0.75 + Math.random() * 0.25,
          size: 5 + Math.random() * 7, rot: Math.random() * Math.PI * 2, vr: (Math.random() - 0.5) * 14,
          color: COLORS[(Math.random() * COLORS.length) | 0],
          shape: shapeRoll < 0.45 ? 'rect' : (shapeRoll < 0.8 ? 'star' : 'circle'),
        });
      }
      ensureLoop();
    }

    function celebrate() {
      const cx = window.innerWidth / 2, cy = window.innerHeight * 0.42;
      burst(cx, cy, { count: 70, power: 640, life: 1.3, spread: 360 });
      setTimeout(() => burst(window.innerWidth * 0.2, window.innerHeight * 0.55, { count: 42, power: 560, angle: -Math.PI / 2.6, spread: 120 }), 140);
      setTimeout(() => burst(window.innerWidth * 0.8, window.innerHeight * 0.55, { count: 42, power: 560, angle: -Math.PI / 1.5, spread: 120 }), 220);
    }

    let resizeTimer = 0;
    function onResize() {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(() => { resize(); syncLoop(); }, 120);
    }

    if (canvas) {
      buildSprites();
      resize();
      window.addEventListener('resize', onResize, { passive: true });
      window.addEventListener('blur', () => { blurred = true; syncPauseClass(); });
      window.addEventListener('focus', () => { blurred = false; syncPauseClass(); });
      document.addEventListener('visibilitychange', syncPauseClass);
    }

    return { burst, celebrate, setDust, resize };
  })();

  // ============================================================ MICROINTERACCIONES
  const Interactive = (() => {
    let lastTilt = null;
    let pendingEl = null;
    let pendingX = 0, pendingY = 0;
    let raf = 0, resetTimer = 0;

    function resetTilt() {
      if (!lastTilt) return;
      lastTilt.classList.remove('tilting');
      lastTilt.style.transform = '';
      lastTilt = null;
    }

    function applyTilt() {
      raf = 0;
      const el = pendingEl;
      if (!el || !el.isConnected) return;
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height) return;
      const px = Math.min(1, Math.max(0, (pendingX - r.left) / r.width));
      const py = Math.min(1, Math.max(0, (pendingY - r.top) / r.height));
      el.style.setProperty('--mx', (px * 100).toFixed(1) + '%');
      el.style.setProperty('--my', (py * 100).toFixed(1) + '%');
      const tiltable = el.classList.contains('stat-card') || el.classList.contains('feature') || el.classList.contains('changelog-item');
      if (tiltable) {
        if (lastTilt && lastTilt !== el) resetTilt();
        lastTilt = el;
        el.classList.add('tilting');
        const rx = (0.5 - py) * 7;
        const ry = (px - 0.5) * 9;
        el.style.transform = `perspective(760px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg) translate3d(0, -2px, 0)`;
      } else {
        resetTilt();
      }
    }

    function scheduleTilt() {
      if (!raf) raf = requestAnimationFrame(applyTilt);
    }

    function clearTilt() {
      pendingEl = null;
      if (resetTimer) { clearTimeout(resetTimer); resetTimer = 0; }
      if (raf) { cancelAnimationFrame(raf); raf = 0; }
      resetTilt();
    }

    function init() {
      // ondas de clic
      document.addEventListener('pointerdown', (ev) => {
        const el = ev.target instanceof Element ? ev.target.closest('.btn, .tab, .seg-btn, .chip-btn, .tb-btn, .f10-link, .link-btn, .backup-row, .changelog-item') : null;
        if (!el || el.disabled) return;
        try {
          const r = el.getBoundingClientRect();
          const size = Math.max(r.width, r.height) * 1.05;
          const span = document.createElement('span');
          span.className = 'ripple';
          span.style.width = span.style.height = size + 'px';
          span.style.left = (ev.clientX - r.left - size / 2) + 'px';
          span.style.top = (ev.clientY - r.top - size / 2) + 'px';
          el.appendChild(span);
          setTimeout(() => span.remove(), 650);
        } catch (_) { /* noop */ }
      }, true);

      // luz que sigue al ratón + inclinación suave en tarjetas (un solo estilo por fotograma)
      document.addEventListener('pointermove', (ev) => {
        const el = ev.target instanceof Element ? ev.target.closest('.tilt') : null;
        if (!el) {
          pendingEl = null;
          if (raf) { cancelAnimationFrame(raf); raf = 0; }
          // Evita parpadeo al cruzar el hueco entre tarjetas: solo suelta tras una pausa breve.
          if (lastTilt && !resetTimer) resetTimer = setTimeout(() => { resetTimer = 0; if (!pendingEl) resetTilt(); }, 90);
          return;
        }
        if (resetTimer) { clearTimeout(resetTimer); resetTimer = 0; }
        pendingEl = el;
        pendingX = ev.clientX;
        pendingY = ev.clientY;
        scheduleTilt();
      }, { passive: true });

      document.addEventListener('pointerleave', clearTilt, true);
      document.documentElement.addEventListener('mouseleave', clearTilt);
      document.addEventListener('pointercancel', clearTilt, true);
      window.addEventListener('blur', clearTilt);
    }

    return { init };
  })();

  window.SFX = {
    unlock: Sound.unlock,
    play: (kind) => Sound.play(kind),
    setEnabled: (v) => { Sound.unlock(); Sound.setEnabled(v); },
    setVolume: (v) => Sound.setVolume(v),
    setPack: (name) => Sound.setPack(name),
    renderCue: (kind, seconds) => Sound.renderCue(kind, seconds),
    get pack() { return Sound.pack; },
    get enabled() { return Sound.enabled; },
  };
  window.BeaseFX = {
    burst: FX.burst,
    celebrate: FX.celebrate,
    setDust: FX.setDust,
    initInteractions: Interactive.init,
  };
})();
