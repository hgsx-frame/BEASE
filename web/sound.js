/* Bease · sonidos sintetizados con Web Audio (sin archivos). Motor único de los dos diseños.
   Expone solo window.SFX = { play, setEnabled, setVolume, setPack, unlock, renderCue, pack, enabled }. */
(() => {
  'use strict';

  const SILENCE = 0.0001;
  const LEAD = 0.006;   // s: margen para que el ataque no quede en el pasado
  const LATE_MS = 250;  // si el contexto tarda más en reanudarse, el sonido se descarta
  const TRIM = 0.9;     // techo de salida después del compresor

  const SOLID = typeof document !== 'undefined' && !!document.documentElement
    && !!document.documentElement.dataset && document.documentElement.dataset.ui === 'solid';
  const DEFAULT_PACK = SOLID ? 'suave' : 'snow';
  // gestos que solo existen en Snow: en Solid no suenan
  const SNOW_ONLY = new Set(['hover', 'xmasOn', 'xmasOff', 'intro']);

  let ctx = null, bus = null, master = null, noise = null, wet = null;
  let enabled = true, volume = 0.7, pack = DEFAULT_PACK;
  const lastPlayed = new Map();

  const clock = () => (typeof performance !== 'undefined' ? performance.now() : Date.now());
  const has = (obj, key) => Object.prototype.hasOwnProperty.call(obj, key);

  // ------------------------------------------------------------ piezas básicas

  // ganancia con ataque lineal y caída exponencial, ya conectada al bus (send: parte que va al eco)
  function envelope(t, peak, attack, decay, send) {
    const g = ctx.createGain();
    g.gain.setValueAtTime(SILENCE, t);
    g.gain.linearRampToValueAtTime(Math.max(SILENCE, peak), t + attack);
    g.gain.exponentialRampToValueAtTime(SILENCE, t + attack + decay);
    g.connect(bus);
    if (send && wet) {
      const w = ctx.createGain();
      w.gain.value = send;
      g.connect(w);
      w.connect(wet);
    }
    return g;
  }

  function oscillator(type, freq, t, end, out) {
    const o = ctx.createOscillator();
    o.type = type;
    o.frequency.setValueAtTime(freq, t);
    o.connect(out);
    o.start(t);
    o.stop(end);
    return o;
  }

  // suelta la rama del grafo cuando su fuente termina
  function release(source, node) {
    source.onended = () => { try { node.disconnect(); } catch (_) { /* noop */ } };
  }

  // ------------------------------------------------------------ instrumentos
  // voz(inicio, frecuencia en Hz, fuerza 0..1, duración relativa)

  // suave: toque redondo de seno, una octava abajo y con ataque mullido
  function suave(t, f, vel, len) {
    const base = f * 0.5;
    const decay = 0.085 * len;
    const g = envelope(t, 0.125 * vel, 0.01, decay);
    const o = oscillator('sine', base * 1.06, t, t + 0.01 + decay + 0.02, g);
    o.frequency.exponentialRampToValueAtTime(base, t + 0.03);
    release(o, g);
  }

  // ráfaga de ruido filtrado; el filtro puede barrer de f0 a f1
  function hiss(t, attack, decay, peak, type, f0, f1, q, send) {
    const end = t + attack + decay + 0.02;
    const src = ctx.createBufferSource();
    src.buffer = noise;
    const flt = ctx.createBiquadFilter();
    flt.type = type;
    flt.Q.setValueAtTime(q, t);
    flt.frequency.setValueAtTime(f0, t);
    if (f1 !== f0) flt.frequency.exponentialRampToValueAtTime(f1, end);
    const g = envelope(t, peak, attack, decay, send);
    src.connect(flt);
    flt.connect(g);
    src.start(t, Math.random() * 0.2);
    src.stop(end);
    release(src, g);
  }

  // nieve: pisada en nieve, un crujido granulado y apagado sobre un golpe redondo y grave
  function snow(t, f, vel, len) {
    const base = f * 0.5;
    const decay = 0.075 + 0.04 * len;
    const g = envelope(t, 0.12 * vel, 0.012, decay, 0.22);
    const o = oscillator('sine', base * 1.15, t, t + 0.012 + decay + 0.02, g);
    o.frequency.exponentialRampToValueAtTime(base * 0.92, t + 0.012 + decay * 0.6);
    release(o, g);

    const cut = 900 + f * 0.9;
    hiss(t, 0.006, 0.04, 0.11 * vel, 'lowpass', cut, cut * 0.45, 0.7, 0.18);
    hiss(t + 0.017, 0.002, 0.016, 0.06 * vel, 'bandpass', cut * 1.3, cut * 1.3, 1.4, 0.1);
    hiss(t + 0.031, 0.002, 0.022, 0.045 * vel, 'bandpass', cut * 0.9, cut * 0.9, 1.4, 0.1);
  }

  // marimba: golpe de maza sobre la lámina y su parcial a cuatro veces, que se apaga enseguida
  function wood(t, f, vel, len) {
    const base = f * 0.75;
    const decay = Math.max(0.11, Math.min(0.45, 0.17 * len));
    const g = envelope(t, 0.17 * vel, 0.003, decay, 0.14);
    release(oscillator('sine', base, t, t + 0.003 + decay + 0.02, g), g);

    const bar = envelope(t, 0.045 * vel, 0.001, decay * 0.22, 0.08);
    release(oscillator('sine', base * 3.93, t, t + decay * 0.22 + 0.02, bar), bar);

    hiss(t, 0.001, 0.01, 0.05 * vel, 'bandpass', base * 6, base * 6, 1.2, 0);
  }

  // burbujas: el tono sube de golpe y revienta; en los gestos de retroceso, baja
  function bubble(t, f, vel, len, down) {
    const rise = 0.045 + 0.022 * Math.min(len, 2);
    const blub = (at, from, to, peak) => {
      const g = envelope(at, peak, rise * 0.55, rise * 0.75, 0.16);
      const o = oscillator('sine', from, at, at + rise * 1.3 + 0.02, g);
      o.frequency.exponentialRampToValueAtTime(to, at + rise);
      release(o, g);
    };
    const low = f * 0.5, high = f * 1.6;
    blub(t, down ? high * 0.75 : low, down ? low * 0.8 : high, 0.15 * vel);
    if (len >= 0.8) blub(t + rise * 0.8, down ? high * 0.6 : low * 1.8, down ? low : high * 1.45, 0.05 * vel);
  }

  // retro 8-bit: onda cuadrada a saltos (con filtro para que no chirríe); un gesto de una sola nota
  // se convierte en un arpegio rápido, ascendente o descendente
  function retro(t, f, vel, len, down, solo) {
    const steps = solo && len >= 0.8 ? (down ? [1.5, 1.26, 1] : [1, 1.26, 1.5]) : [1];
    const step = steps.length > 1 ? 0.024 * Math.min(len, 1.6) : 0.026 + 0.022 * len;
    const hold = step * steps.length;
    const end = t + hold + 0.02;
    const peak = 0.062 * vel;
    const g = ctx.createGain();
    g.gain.setValueAtTime(SILENCE, t);
    g.gain.linearRampToValueAtTime(peak, t + 0.002);
    g.gain.setValueAtTime(peak, t + hold);
    g.gain.exponentialRampToValueAtTime(SILENCE, end);
    g.connect(bus);
    const low = ctx.createBiquadFilter();
    low.type = 'lowpass';
    low.Q.setValueAtTime(0.5, t);
    low.frequency.setValueAtTime(3600, t);
    low.connect(g);
    const a = f * 0.5;
    const o = oscillator('square', a * steps[0], t, end, low);
    for (let i = 1; i < steps.length; i++) o.frequency.setValueAtTime(a * steps[i], t + step * i);
    release(o, g);
  }

  // pulso: golpe grave muy corto; el barrido inicial le da ataque en altavoces pequeños
  function pulso(t, f, vel, len) {
    const base = Math.max(65, Math.min(340, f / 4.5));
    const decay = 0.04 + 0.025 * len;
    const g = envelope(t, 0.22 * vel, 0.002, decay);
    const o = oscillator('sine', base * 2.6, t, t + 0.002 + decay + 0.02, g);
    o.frequency.exponentialRampToValueAtTime(base, t + 0.022);
    release(o, g);

    const edge = envelope(t, 0.04 * vel, 0.001, 0.012);
    release(oscillator('triangle', base * 6, t, t + 0.03, edge), edge);
  }

  const PACKS = { suave, pulso, snow, wood, bubble, retro };
  // cuánto soplo ambiental (ver AIR) acompaña a cada paquete; suave y pulso no llevan
  const AIR_LEVEL = { suave: 0, pulso: 0, snow: 1, wood: 0.35, bubble: 0.25, retro: 0.3 };

  // ------------------------------------------------------------ gestos
  const A3 = 220, C4 = 261.63, DS4 = 311.13, E4 = 329.63, G4 = 392, A4 = 440, C5 = 523.25,
    D5 = 587.33, E5 = 659.25, G5 = 783.99, A5 = 880, C6 = 1046.5, E6 = 1318.5, G6 = 1568,
    B4 = 493.88, GS5 = 830.61, B5 = 987.77;

  // notes: [Hz, inicio en s, fuerza, duración relativa]; gap: ms mínimos entre repeticiones;
  // down: gesto de retroceso o fallo
  const KINDS = {
    hover: { gap: 70, notes: [[G6, 0, 0.16, 0.35]] },
    click: { gap: 45, notes: [[E5, 0, 0.9, 1]] },
    tick: { gap: 40, notes: [[C6, 0, 0.4, 0.5]] },
    winclick: { gap: 80, notes: [[A4, 0, 0.75, 0.9]] },
    select: { gap: 55, notes: [[A5, 0, 0.75, 0.9]] },
    tab: { gap: 80, notes: [[G4, 0, 0.7, 0.9], [D5, 0.045, 0.8, 1.1]] },
    toggle: { gap: 70, notes: [[D5, 0, 0.85, 0.8], [D5, 0.065, 0.55, 0.8]] },
    toggleOn: { gap: 70, notes: [[C5, 0, 0.8, 0.9], [G5, 0.065, 0.95, 1.2]] },
    toggleOff: { down: true, gap: 70, notes: [[G5, 0, 0.8, 0.9], [C5, 0.065, 0.8, 1.2]] },
    open: { gap: 100, notes: [[E4, 0, 0.65, 1], [A4, 0.04, 0.7, 1], [E5, 0.08, 0.75, 1.3]] },
    close: { down: true, gap: 100, notes: [[E5, 0, 0.7, 0.9], [A4, 0.05, 0.65, 1.1]] },
    save: { gap: 220, notes: [[C5, 0, 0.8, 1.2], [E5, 0.085, 0.8, 1.2], [G5, 0.17, 0.9, 2.2]] },
    sparkle: { gap: 220, notes: [[G5, 0, 0.55, 1], [C6, 0.055, 0.55, 1], [E6, 0.11, 0.55, 1], [G6, 0.165, 0.5, 1.8]] },
    error: { down: true, gap: 180, notes: [[DS4, 0, 1, 1.3], [A3, 0.12, 1, 2]] },
    launch: { gap: 700, notes: [[C4, 0, 0.6, 1.4], [G4, 0.085, 0.7, 1.4], [C5, 0.17, 0.75, 1.6], [E5, 0.255, 0.8, 1.8], [G5, 0.34, 0.85, 2.8]] },
    launchDone: { gap: 500, notes: [[G5, 0, 0.75, 1.4], [E5, 0.08, 0.55, 2.8], [C6, 0.08, 0.75, 2.8]] },
    stop: { down: true, gap: 350, notes: [[G5, 0, 0.75, 1.1], [E5, 0.085, 0.7, 1.2], [C5, 0.17, 0.65, 1.5], [G4, 0.255, 0.65, 2.4]] },
    xmasOn: { gap: 300, notes: [[E5, 0.08, 0.6, 1.2], [GS5, 0.155, 0.6, 1.2], [B5, 0.23, 0.6, 1.2], [E6, 0.305, 0.6, 2.2]] },
    xmasOff: { down: true, gap: 300, notes: [[E5, 0, 0.6, 1.2], [B4, 0.09, 0.55, 1.4], [E4, 0.18, 0.5, 2]] },
    intro: { gap: 1000, notes: [[C5, 0, 0.5, 2], [E5, 0.13, 0.5, 2], [G5, 0.26, 0.5, 2], [C6, 0.39, 0.5, 3]] },
  };

  // soplos: [inicio, ataque, caída, volumen, filtro, Hz inicial, Hz final, Q]
  const AIR = {
    tab: [[0, 0.02, 0.12, 0.03, 'bandpass', 600, 2400, 0.8]],
    save: [[0.05, 0.06, 0.35, 0.02, 'highpass', 5200, 5200, 0.6]],
    launch: [[0, 0.25, 0.75, 0.09, 'bandpass', 220, 3600, 0.9]],
    launchDone: [[0, 0.02, 0.4, 0.025, 'highpass', 6400, 6400, 0.6]],
    xmasOn: [0, 1, 2, 3, 4, 5, 6].map(i => [i * 0.055, 0.004, 0.045, 0.045 + (i % 2) * 0.015, 'bandpass', 3800 + (i % 3) * 500, 3800 + (i % 3) * 500, 6]),
    xmasOff: [[0, 0.04, 0.4, 0.05, 'bandpass', 2600, 500, 0.9]],
    intro: [[0.1, 0.4, 0.6, 0.015, 'highpass', 5600, 5600, 0.6]],
  };

  // ------------------------------------------------------------ motor
  // monta la cadena de salida en un contexto (en vivo o fuera de línea)
  function graph(c, level) {
    const input = c.createGain();
    const comp = c.createDynamicsCompressor();
    comp.threshold.value = -12;
    comp.knee.value = 6;
    comp.ratio.value = 12;
    comp.attack.value = 0.003;
    comp.release.value = 0.12;
    const out = c.createGain();
    out.gain.value = level;
    input.connect(comp);
    comp.connect(out);
    out.connect(c.destination);

    const buffer = c.createBuffer(1, Math.ceil(c.sampleRate * 1.5), c.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;

    // eco corto: ruido con caída exponencial como respuesta del recinto
    const impulse = c.createBuffer(1, Math.ceil(c.sampleRate * 0.6), c.sampleRate);
    const tail = impulse.getChannelData(0);
    for (let i = 0; i < tail.length; i++) tail[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / tail.length, 3);
    const room = c.createConvolver();
    room.buffer = impulse;
    const send = c.createGain();
    send.gain.value = 0.6;
    send.connect(room);
    room.connect(input);

    return { ctx: c, bus: input, master: out, noise: buffer, wet: send };
  }

  function build() {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    try {
      ({ ctx, bus, master, noise, wet } = graph(new AC(), volume * TRIM));
    } catch (_) { /* sin audio: play() no hace nada */ }
  }

  function resume() {
    try { return Promise.resolve(ctx.resume()).catch(() => {}); } catch (_) { return Promise.resolve(); }
  }

  // programa todas las notas y soplos de un gesto a partir de t0
  function schedule(name, t0) {
    const voice = PACKS[pack];
    const { notes, down } = KINDS[name];
    for (const [f, at, vel, len] of notes) voice(t0 + at, f, vel, len, !!down, notes.length === 1);
    const level = AIR_LEVEL[pack];
    if (!level || !has(AIR, name)) return;
    for (const [at, attack, decay, peak, type, f0, f1, q] of AIR[name]) {
      hiss(t0 + at, attack, decay, peak * level, type, f0, f1, q, 0.2);
    }
  }

  function render(name) {
    try { schedule(name, ctx.currentTime + LEAD); } catch (_) { /* un fallo de audio nunca debe romper la interfaz */ }
  }

  function unlock() {
    if (!ctx || ctx.state === 'closed') build();
    if (ctx && ctx.state !== 'running') resume();
  }

  function play(kind) {
    if (!ctx || !enabled || volume <= 0 || (SOLID && SNOW_ONLY.has(kind))) return;
    const name = has(KINDS, kind) ? kind : 'click';
    const at = clock();
    if (at - (lastPlayed.get(name) ?? -Infinity) < KINDS[name].gap) return;
    lastPlayed.set(name, at);
    if (ctx.state === 'running') { render(name); return; }
    // suspendido: si se programara ahora, todo lo acumulado sonaría de golpe al reanudar
    resume().then(() => {
      if (enabled && ctx.state === 'running' && clock() - at < LATE_MS) render(name);
    });
  }

  function setEnabled(value) {
    enabled = !!value;
  }

  function setVolume(value) {
    const v = Number(value);
    if (!Number.isFinite(v)) return;
    volume = Math.max(0, Math.min(1, v));
    if (!master) return;
    try { master.gain.setTargetAtTime(volume * TRIM, ctx.currentTime, 0.02); } catch (_) { /* noop */ }
  }

  function setPack(id) {
    pack = has(PACKS, id) ? id : DEFAULT_PACK;
  }

  // el navegador solo permite crear o reanudar audio dentro de un gesto del usuario
  const GESTURES = ['pointerdown', 'pointerup', 'keydown'];
  function onGesture() {
    unlock();
    if (ctx && ctx.state === 'running') {
      for (const type of GESTURES) document.removeEventListener(type, onGesture, true);
    }
  }
  if (typeof document !== 'undefined') {
    for (const type of GESTURES) document.addEventListener(type, onGesture, true);
  }

  // Genera el sonido de un gesto con el paquete actual, para el menu del juego.
  function renderCue(kind, seconds) {
    const live = { ctx, bus, master, noise, wet };
    try {
      const OAC = window.OfflineAudioContext || window.webkitOfflineAudioContext;
      const c = new OAC(1, Math.ceil(44100 * seconds), 44100);
      ({ ctx, bus, master, noise, wet } = graph(c, TRIM));
      schedule(has(KINDS, kind) ? kind : 'click', LEAD);
      return c.startRendering();
    } catch (err) {
      return Promise.reject(err);
    } finally {
      ({ ctx, bus, master, noise, wet } = live);
    }
  }

  window.SFX = {
    play, setEnabled, setVolume, setPack, unlock, renderCue,
    get pack() { return pack; },
    get enabled() { return enabled; },
  };
})();
